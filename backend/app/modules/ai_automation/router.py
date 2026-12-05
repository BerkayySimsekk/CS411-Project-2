from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import Role, WorkflowStatus
from app.core.security import get_current_user, require_roles
from app.modules.ai_automation.notification_service import list_notifications, mark_notification_read
from app.modules.ai_automation.ollama_client import OllamaError
from app.modules.ai_automation.onboarding_service import (
    complete_onboarding_review,
    link_onboarding_document,
    list_onboarding_reviews,
    register_onboarding_event_subscriber,
)
from app.modules.ai_automation.schemas import (
    CopilotChatIn,
    CopilotChatOut,
    LeaveWorkflowTaskOut,
    ModuleStarterSummaryOut,
    NotificationOut,
    OnboardingDocumentLink,
    OnboardingReviewOut,
)
from app.modules.ai_automation.service import chat_with_copilot, get_ai_automation_starter_summary
from app.modules.ai_automation.workflow_service import decide_leave_task, list_pending_leave_tasks
from app.modules.auth.models import User
from app.modules.core_hr.schemas import LeaveDecisionRequest, LeaveRequestOut

router = APIRouter(
    prefix="/ai",
    tags=["Module 4: AI & Process Automation (Person 4)"],
)
register_onboarding_event_subscriber()


@router.get("/starter-summary", response_model=ModuleStarterSummaryOut)
def read_starter_summary(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> ModuleStarterSummaryOut:
    return get_ai_automation_starter_summary(db)


@router.post("/copilot/chat", response_model=CopilotChatOut)
def post_copilot_chat(
    body: CopilotChatIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CopilotChatOut:
    try:
        return chat_with_copilot(db, body.question, current_user)
    except OllamaError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="HR Copilot is temporarily unavailable. Please try again later.",
        ) from exc


@router.get("/workflows", response_model=list[LeaveWorkflowTaskOut])
def read_pending_workflows(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.MANAGER)),
) -> list[LeaveWorkflowTaskOut]:
    return list_pending_leave_tasks(db, current_user)


@router.post("/workflows/{workflow_id}/decide", response_model=LeaveRequestOut)
def post_workflow_decision(
    workflow_id: int,
    body: LeaveDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.MANAGER)),
) -> LeaveRequestOut:
    return decide_leave_task(db, workflow_id, body, current_user)


@router.get("/notifications", response_model=list[NotificationOut])
def read_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_notifications(db, current_user)


@router.patch("/notifications/{notification_id}/read", response_model=NotificationOut)
def read_notification(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return mark_notification_read(db, notification_id, current_user)


@router.get("/workflows/onboarding", response_model=list[OnboardingReviewOut])
def read_onboarding_reviews(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> list[OnboardingReviewOut]:
    return list_onboarding_reviews(db, current_user)


@router.patch("/workflows/onboarding/{workflow_id}/document", response_model=OnboardingDocumentLink)
def patch_onboarding_document(
    workflow_id: int,
    body: OnboardingDocumentLink,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> OnboardingDocumentLink:
    link_onboarding_document(db, workflow_id, body.document_id, current_user)
    return body


@router.post("/workflows/onboarding/{workflow_id}/complete")
def post_onboarding_completion(
    workflow_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> dict[str, WorkflowStatus]:
    complete_onboarding_review(db, workflow_id, current_user)
    return {"status": WorkflowStatus.APPROVED}


# TODO (Person 4): Add routes for policies, recommendations, surveys, and recognitions.
