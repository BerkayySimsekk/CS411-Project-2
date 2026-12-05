from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import Role, WorkflowStatus
from app.core.security import get_current_user, require_roles
from app.modules.ai_automation.engagement_router import router as engagement_router
from app.modules.ai_automation.decision_router import router as decision_router
from app.modules.ai_automation.models import TrainingRecommendation
from app.modules.ai_automation.notification_service import list_notifications, mark_notification_read
from app.modules.ai_automation.ollama_client import OllamaError
from app.modules.ai_automation.onboarding_service import (
    complete_onboarding_review,
    get_onboarding_preview,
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
    TrainingDecisionIn,
    TrainingGenerationOut,
    TrainingRecommendationOut,
)
from app.modules.ai_automation.service import chat_with_copilot, get_ai_automation_starter_summary
from app.modules.ai_automation.training_recommendation_service import (
    decide_recommendation,
    generate_training_recommendations,
    list_training_recommendations,
)
from app.modules.ai_automation.workflow_service import decide_leave_task, list_pending_leave_tasks
from app.modules.auth.models import User
from app.modules.core_hr.schemas import LeaveDecisionRequest, LeaveRequestOut

router = APIRouter(
    prefix="/ai",
    tags=["Module 4: AI & Process Automation (Person 4)"],
)
router.include_router(engagement_router)
router.include_router(decision_router)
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


@router.get("/workflows/onboarding/{workflow_id}/preview")
def read_onboarding_preview(
    workflow_id: int,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> dict[str, str | None]:
    response.headers["Cache-Control"] = "no-store"
    return get_onboarding_preview(db, workflow_id, current_user)


@router.get("/training-recommendations/employees/{employee_id}", response_model=list[TrainingRecommendationOut])
def read_training_recommendations(
    employee_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(Role.HR_ADMIN)),
):
    return list_training_recommendations(db, employee_id)


@router.post("/training-recommendations/employees/{employee_id}/generate", response_model=TrainingGenerationOut)
def post_training_recommendations(
    employee_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> TrainingGenerationOut:
    try:
        return generate_training_recommendations(db, employee_id)
    except OllamaError as exc:
        raise HTTPException(
            status_code=503,
            detail="Training explanations are temporarily unavailable. Please try again.",
        ) from exc


@router.post("/training-recommendations/{recommendation_id}/decide", response_model=TrainingRecommendationOut)
def post_training_decision(
    recommendation_id: int,
    body: TrainingDecisionIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
):
    return decide_recommendation(db, recommendation_id, body, current_user, TrainingRecommendation)


# TODO (Person 4): Add policy management routes.
