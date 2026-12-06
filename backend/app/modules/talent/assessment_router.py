from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.auth.models import User
from app.modules.talent import assessment_service as service
from app.modules.talent.assessment_schemas import (
    AssessmentDraftInput, AssessmentEditor, AssessmentPublish,
    AssessmentResult, AssessmentSubmission, PublishedAssessment,
)

router = APIRouter(prefix="/learning")


@router.get("/courses/{course_id}/assessment/editor", response_model=AssessmentEditor)
def get_editor(course_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.read_assessment_editor(db, user, course_id)


@router.put("/courses/{course_id}/assessment/editor", response_model=AssessmentEditor)
def save_editor(course_id: int, payload: AssessmentDraftInput, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.save_assessment_draft(db, user, course_id, payload)


@router.post("/courses/{course_id}/assessment/publish", response_model=AssessmentEditor)
def publish(course_id: int, payload: AssessmentPublish, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.publish_assessment(db, user, course_id, payload.version, payload.revision)


@router.get("/enrollments/{enrollment_id}/assessment", response_model=PublishedAssessment | None)
def get_assessment(enrollment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.read_published_assessment(db, user, enrollment_id)


@router.post("/enrollments/{enrollment_id}/assessment", response_model=AssessmentResult)
def submit(enrollment_id: int, payload: AssessmentSubmission, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.submit_assessment(db, user, enrollment_id, payload)


@router.get("/employees/{employee_id}/enrollments/{enrollment_id}/assessment-results", response_model=list[AssessmentResult])
def results(employee_id: int, enrollment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.list_assessment_results(db, user, employee_id, enrollment_id)
