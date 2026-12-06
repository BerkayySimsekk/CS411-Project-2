from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.auth.models import User
from app.modules.talent import course_authoring_service as service
from app.modules.talent.course_authoring_schemas import AuthoredCourse, CourseAuthoringInput, CourseAuthoringUpdate, CourseDecision
from app.modules.talent.learning_schemas import LearningSkill

router = APIRouter(prefix="/learning/authoring")


@router.get("/skills", response_model=list[LearningSkill])
def skills(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.list_authoring_skills(db, user)


@router.get("/courses", response_model=list[AuthoredCourse])
def courses(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.list_authored_courses(db, user)


@router.post("/courses", response_model=AuthoredCourse, status_code=201)
def create(payload: CourseAuthoringInput, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.create_course_draft(db, user, payload)


@router.put("/courses/{course_id}", response_model=AuthoredCourse)
def edit(course_id: int, payload: CourseAuthoringUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.update_course_draft(db, user, course_id, payload)


@router.post("/courses/{course_id}/decision", response_model=AuthoredCourse)
def decide(course_id: int, payload: CourseDecision, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.decide_course(db, user, course_id, payload)
