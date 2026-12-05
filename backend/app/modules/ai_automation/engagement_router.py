from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import Role
from app.core.security import get_current_user, require_roles
from app.modules.ai_automation import engagement_service
from app.modules.ai_automation.engagement_schemas import (
    CommentAnalysisOut,
    KudosIn,
    KudosInboxOut,
    SurveyOut,
    SurveyPublishIn,
    SurveyRatingsOut,
    SurveyResponseIn,
)
from app.modules.ai_automation.ollama_client import OllamaError
from app.modules.auth.models import User


router = APIRouter(prefix="/engagement")


@router.get("/surveys")
def read_surveys(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[SurveyOut]:
    return engagement_service.list_surveys(db, user)


@router.post("/surveys", status_code=201)
def post_survey(
    body: SurveyPublishIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> SurveyOut:
    return engagement_service.publish_survey(db, body, user)


@router.post("/surveys/{survey_id}/responses", status_code=201)
def post_survey_response(
    survey_id: int,
    body: SurveyResponseIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, int]:
    return {"id": engagement_service.submit_survey_response(db, survey_id, body, user)}


@router.get("/surveys/{survey_id}/ratings")
def read_survey_ratings(
    survey_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> SurveyRatingsOut:
    return engagement_service.get_survey_ratings(db, survey_id)


@router.post("/surveys/{survey_id}/analysis")
def post_survey_analysis(
    survey_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> CommentAnalysisOut | None:
    try:
        return engagement_service.analyze_survey_comments(db, survey_id)
    except OllamaError as exc:
        raise HTTPException(
            status_code=503, detail="Comment analysis is temporarily unavailable. Ratings are still available."
        ) from exc


@router.get("/kudos")
def read_kudos(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> KudosInboxOut:
    return engagement_service.list_kudos(db, user)


@router.post("/kudos", status_code=201)
def post_kudos(
    body: KudosIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> dict[str, int]:
    return {"id": engagement_service.send_kudos(db, body, user)}
