from typing import Any
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.enums import CandidateStage, Role, WorkflowStatus
from app.core.events import event_bus
from app.core.workflow_hook import workflow_hook
from app.modules.ai_automation.models import OnboardingReview, WorkflowRequest
from app.modules.ai_automation.schemas import OnboardingDocumentOut, OnboardingReviewOut
from app.modules.auth.models import User
from app.modules.core_hr.hris_service import MAX_DOCUMENT_BYTES, get_document_for_download, valid_document_content
from app.modules.core_hr.models import Employee, EmployeeDocument
from app.modules.talent.models import Candidate
from app.modules.talent.cv_text import extract_cv_text


REQUEST_TYPE = "ONBOARDING_DOCUMENT_REVIEW"
ONBOARDING_DOCUMENT_CATEGORIES = ("CONTRACT", "IDENTIFICATION", "CERTIFICATE", "POLICY_ACK")


def ensure_onboarding_review(
    db: Session, candidate_id: int, employee_id: int, assignee: User
) -> None:
    if db.get(OnboardingReview, candidate_id) is not None:
        return

    # Serialize replays for this hire before checking again and submitting the task.
    claim = db.execute(
        update(Candidate)
        .where(
            Candidate.id == candidate_id,
            Candidate.stage == CandidateStage.HIRED.value,
            Candidate.hired_employee_id == employee_id,
        )
        .values(stage=Candidate.stage)
    )
    if claim.rowcount != 1 or db.get(OnboardingReview, candidate_id) is not None:
        return

    workflow_id = workflow_hook.submit_request(
        db,
        request_type=REQUEST_TYPE,
        requester_employee_id=employee_id,
        approver_employee_id=assignee.employee_id,
        title="Review onboarding document",
        payload={"candidate_id": candidate_id},
    )
    db.add(
        OnboardingReview(
            candidate_id=candidate_id,
            workflow_request_id=workflow_id,
            assignee_user_id=assignee.id,
        )
    )
    db.flush()


def _handle_candidate_hired(payload: dict[str, Any], db: Session | None) -> None:
    if db is None or (user_id := payload.get("hired_by_user_id")) is None:
        return
    assignee = db.get(User, user_id)
    if assignee is not None and assignee.is_active and assignee.role == Role.HR_ADMIN.value:
        ensure_onboarding_review(db, payload["candidate_id"], payload["employee_id"], assignee)


def register_onboarding_event_subscriber() -> None:
    event_bus.subscribe("candidate.hired", _handle_candidate_hired)


def _assigned_reviews(current_user: User):
    return (
        select(OnboardingReview, WorkflowRequest, Employee)
        .join(WorkflowRequest, WorkflowRequest.id == OnboardingReview.workflow_request_id)
        .join(Employee, Employee.id == WorkflowRequest.requester_employee_id)
        .where(
            OnboardingReview.assignee_user_id == current_user.id,
            WorkflowRequest.request_type == REQUEST_TYPE,
        )
    )


def list_onboarding_reviews(db: Session, current_user: User) -> list[OnboardingReviewOut]:
    rows = db.execute(
        _assigned_reviews(current_user).order_by(WorkflowRequest.created_at.desc(), WorkflowRequest.id.desc())
    ).all()
    documents_by_employee: dict[int, list[OnboardingDocumentOut]] = {}
    if rows:
        documents = db.scalars(
            select(EmployeeDocument)
            .where(
                EmployeeDocument.employee_id.in_({employee.id for _, _, employee in rows}),
                EmployeeDocument.category.in_(ONBOARDING_DOCUMENT_CATEGORIES),
            )
            .order_by(EmployeeDocument.uploaded_at.desc(), EmployeeDocument.id.desc())
        )
        for document in documents:
            documents_by_employee.setdefault(document.employee_id, []).append(
                OnboardingDocumentOut.model_validate(document)
            )
    return [
        OnboardingReviewOut(
            id=workflow.id,
            employee_id=employee.id,
            employee_name=f"{employee.first_name} {employee.last_name}",
            status=workflow.status,
            document_id=review.document_id,
            documents=documents_by_employee.get(employee.id, []),
        )
        for review, workflow, employee in rows
    ]


def _lock_pending_review(
    db: Session, workflow_id: int, current_user: User
) -> tuple[OnboardingReview, WorkflowRequest]:
    row = db.execute(
        _assigned_reviews(current_user).where(WorkflowRequest.id == workflow_id)
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Assigned onboarding review not found.")

    # Serialize document changes and completion, including on SQLite.
    claim = db.execute(
        update(WorkflowRequest)
        .where(WorkflowRequest.id == workflow_id, WorkflowRequest.status == WorkflowStatus.PENDING.value)
        .values(status=WorkflowRequest.status)
    )
    if claim.rowcount != 1:
        raise HTTPException(status_code=409, detail="This onboarding review is already closed.")
    review, workflow, _ = row
    db.refresh(review, ["document_id"])
    return review, workflow


def link_onboarding_document(
    db: Session, workflow_id: int, document_id: int, current_user: User
) -> None:
    review, workflow = _lock_pending_review(db, workflow_id, current_user)
    document = db.scalar(
        select(EmployeeDocument).where(
            EmployeeDocument.id == document_id,
            EmployeeDocument.employee_id == workflow.requester_employee_id,
            EmployeeDocument.category.in_(ONBOARDING_DOCUMENT_CATEGORIES),
        )
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Eligible document for this employee not found.")
    review.document_id = document.id
    db.commit()


def complete_onboarding_review(db: Session, workflow_id: int, current_user: User) -> None:
    review, workflow = _lock_pending_review(db, workflow_id, current_user)
    if review.document_id is None:
        raise HTTPException(status_code=409, detail="Attach an onboarding document before completing the review.")
    get_document_for_download(db, review.document_id, current_user)
    workflow.status = WorkflowStatus.APPROVED.value
    db.commit()


def get_onboarding_preview(db: Session, workflow_id: int, current_user: User) -> dict[str, str | None]:
    row = db.execute(
        _assigned_reviews(current_user).where(WorkflowRequest.id == workflow_id)
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Assigned onboarding review not found.")
    review, workflow, _ = row
    if review.document_id is None:
        return {"text": None, "message": "Attach a document before requesting a preview."}
    document, path = get_document_for_download(db, review.document_id, current_user)
    if document.employee_id != workflow.requester_employee_id:
        raise HTTPException(status_code=404, detail="Eligible document for this employee not found.")
    extension = Path(document.file_name).suffix.lower()
    if extension in {".txt", ".csv", ".docx", ".pdf"}:
        try:
            with path.open("rb") as file:
                data = file.read(MAX_DOCUMENT_BYTES + 1)
            if len(data) <= MAX_DOCUMENT_BYTES and valid_document_content(extension, data):
                source_name = "preview.txt" if extension == ".csv" else document.file_name
                text = extract_cv_text(source_name, data, max_pdf_pages=3).strip()[:2500]
                if text:
                    return {"text": text, "message": None}
        except Exception:
            # Document parsers can reject malformed or encrypted files independently of upload validation.
            pass
    return {"text": None, "message": "Text preview unavailable. Download the document for manual review."}
