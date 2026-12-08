from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import Role
from app.core.security import require_roles
from app.modules.ai_automation import decision_service
from app.modules.ai_automation.decision_schemas import DecisionEvaluation, DecisionKind, DecisionOut, Subject
from app.modules.ai_automation.models import DecisionRecommendation
from app.modules.ai_automation.ollama_client import OllamaError
from app.modules.ai_automation.schemas import TrainingDecisionIn
from app.modules.ai_automation.training_recommendation_service import decide_recommendation
from app.modules.auth.models import User

router = APIRouter(prefix="/decision-support")
require_hr = require_roles(Role.HR_ADMIN)


@router.get("/{kind}/subjects")
def subjects(kind: DecisionKind, db: Session = Depends(get_db), _user: User = Depends(require_hr)) -> list[Subject]:
    return decision_service.list_subjects(db, kind)


@router.get("/{kind}/{subject_id}", response_model=list[DecisionOut])
def recommendations(kind: DecisionKind, subject_id: int, db: Session = Depends(get_db), _user: User = Depends(require_hr)):
    return decision_service.list_recommendations(db, kind, subject_id)


@router.post("/{kind}/{subject_id}/evaluate")
def evaluate(kind: DecisionKind, subject_id: int, db: Session = Depends(get_db), _user: User = Depends(require_hr)) -> DecisionEvaluation:
    try:
        return decision_service.evaluate(db, kind, subject_id)
    except OllamaError as exc:
        raise HTTPException(status_code=503, detail="Evidence explanation is temporarily unavailable.") from exc


@router.post("/recommendations/{recommendation_id}/decide", response_model=DecisionOut)
def decide(
    recommendation_id: int, body: TrainingDecisionIn,
    db: Session = Depends(get_db), user: User = Depends(require_hr),
):
    record = decide_recommendation(db, recommendation_id, body, user, DecisionRecommendation)
    return decision_service.recommendation_out(record)
