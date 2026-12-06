from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.auth.models import User
from app.modules.talent.certificate_pdf import render_certificate
from app.modules.talent.certificate_schemas import CompletionApprovalInput, CompletionReview
from app.modules.talent.certificate_service import approve_completion, get_authorized_certificate, read_completion_review

router = APIRouter(prefix="/learning/employees/{employee_id}/enrollments/{enrollment_id}")


@router.get("/completion-review", response_model=CompletionReview)
def read_review(employee_id: int, enrollment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return read_completion_review(db, user, employee_id, enrollment_id)


@router.post("/completion-review", response_model=CompletionReview)
def approve_review(
    employee_id: int, enrollment_id: int, payload: CompletionApprovalInput,
    db: Session = Depends(get_db), user: User = Depends(get_current_user),
):
    return approve_completion(db, user, employee_id, enrollment_id, payload)


@router.get("/certificate", response_class=Response, responses={200: {"content": {"application/pdf": {}}}})
def download_certificate(
    employee_id: int, enrollment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user),
) -> Response:
    approval = get_authorized_certificate(db, user, employee_id, enrollment_id)
    return Response(
        render_certificate(approval), media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{approval.certificate_reference}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )
