from datetime import date

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.auth.models import User
from app.modules.talent.assessment_router import router as assessment_router
from app.modules.talent.ats_schemas import (
    CandidateCreate,
    CandidateOut,
    CandidatePage,
    CandidateUpdate,
    HireManagerPage,
    HireRequest,
    HireResult,
    RequisitionCreate,
    RequisitionOut,
    RequisitionPage,
    RequisitionStatusUpdate,
    ScorecardCreate,
    SkillTickUpdate,
)
from app.modules.talent.ats_service import (
    add_scorecard,
    create_candidate,
    create_candidate_with_cv,
    create_requisition,
    get_requisition,
    hire_candidate,
    list_candidates,
    list_hire_managers,
    list_requisitions,
    open_candidate_cv,
    replace_candidate_cv,
    set_skill_ticks,
    update_candidate,
    update_requisition_status,
)
from app.modules.talent.career_paths import router as career_paths_router
from app.modules.talent.certificate_router import router as certificate_router
from app.modules.talent.checklist_schemas import ChecklistOut, ChecklistPage
from app.modules.talent.checklist_service import (
    complete_offboarding_item,
    complete_offboarding_task,
    complete_onboarding_item,
    complete_onboarding_task,
    list_offboarding_checklists,
    list_onboarding_checklists,
    register_checklist_event_subscribers,
)
from app.modules.talent.course_authoring_router import router as course_authoring_router
from app.modules.talent.learning_schemas import CourseDetailsUpdate, EmployeeLearningProfile, EnrollmentCreate, LearningCourse, LearningEnrollment
from app.modules.talent.learning_service import (
    enroll_employee,
    get_employee_learning_profile,
    list_enrollments,
    list_learning_courses,
    update_course_details,
)
from app.modules.talent.nine_box import router as nine_box_router
from app.modules.talent.performance_schemas import (
    DEFAULT_PERIOD,
    FeedbackCreate,
    FeedbackOut,
    FeedbackPage,
    GoalContextOut,
    GoalCreate,
    GoalOut,
    GoalPage,
    GoalUpdate,
    PerformanceEmployeePage,
    ReviewCreate,
    ReviewOut,
    ReviewPage,
    ReviewUpdate,
)
from app.modules.talent.performance_service import (
    create_feedback,
    create_goal,
    create_review,
    get_goal_context,
    list_feedback,
    list_goals,
    list_reviews,
    list_scope_employees,
    update_goal,
    update_review,
)
from app.modules.talent.schema_guard import ensure_talent_ats_schema
from app.modules.talent.schemas import ModuleStarterSummaryOut
from app.modules.talent.service import get_talent_starter_summary
from app.modules.talent.succession_router import router as succession_router

ensure_talent_ats_schema()
register_checklist_event_subscribers()

router = APIRouter(prefix="/talent", tags=["Module 2: Talent & Development (Person 2)"])
router.include_router(assessment_router)
router.include_router(certificate_router)
router.include_router(course_authoring_router)
router.include_router(nine_box_router)
router.include_router(career_paths_router)
router.include_router(succession_router)


@router.get("/learning/courses", response_model=list[LearningCourse])
def read_learning_courses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[LearningCourse]:
    return list_learning_courses(db, current_user)


@router.get("/learning/employees/{employee_id}/skill-gaps", response_model=EmployeeLearningProfile)
def read_employee_skill_gaps(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EmployeeLearningProfile:
    return get_employee_learning_profile(db, current_user, employee_id)


@router.put("/learning/courses/{course_id}/details", response_model=LearningCourse)
def put_learning_course_details(
    course_id: int,
    payload: CourseDetailsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LearningCourse:
    return update_course_details(db, current_user, course_id, payload)


@router.get("/learning/employees/{employee_id}/enrollments", response_model=list[LearningEnrollment])
def read_learning_enrollments(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[LearningEnrollment]:
    return list_enrollments(db, current_user, employee_id)


@router.post("/learning/employees/{employee_id}/enrollments", response_model=LearningEnrollment, status_code=201)
def post_learning_enrollment(
    employee_id: int,
    payload: EnrollmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LearningEnrollment:
    return enroll_employee(db, current_user, employee_id, payload.course_id)


@router.get("/starter-summary", response_model=ModuleStarterSummaryOut)
def read_starter_summary(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> ModuleStarterSummaryOut:
    return get_talent_starter_summary(db)


@router.get("/requisitions", response_model=RequisitionPage)
def read_requisitions(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RequisitionPage:
    return list_requisitions(
        db,
        current_user,
        limit=limit,
        offset=offset,
        status_filter=status_filter,
    )


@router.post("/requisitions", response_model=RequisitionOut, status_code=201)
def post_requisition(
    payload: RequisitionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RequisitionOut:
    return create_requisition(db, current_user, payload)


@router.get("/requisitions/{requisition_id}", response_model=RequisitionOut)
def read_requisition(
    requisition_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RequisitionOut:
    return get_requisition(db, current_user, requisition_id)


@router.get("/requisitions/{requisition_id}/hire-managers", response_model=HireManagerPage)
def read_hire_managers(
    requisition_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HireManagerPage:
    return list_hire_managers(db, current_user, requisition_id)


@router.patch("/requisitions/{requisition_id}", response_model=RequisitionOut)
def patch_requisition_status(
    requisition_id: int,
    payload: RequisitionStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RequisitionOut:
    return update_requisition_status(db, current_user, requisition_id, payload)


@router.get("/requisitions/{requisition_id}/candidates", response_model=CandidatePage)
def read_candidates(
    requisition_id: int,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidatePage:
    return list_candidates(db, current_user, requisition_id, limit=limit, offset=offset)


@router.post("/candidates", response_model=CandidateOut, status_code=201)
def post_candidate(
    payload: CandidateCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateOut:
    return create_candidate(db, current_user, payload)


@router.post("/candidates/upload", response_model=CandidateOut, status_code=201)
def post_candidate_upload(
    requisition_id: int = Form(...),
    full_name: str = Form(...),
    email: str = Form(...),
    phone: str | None = Form(default=None),
    applied_date: date | None = Form(default=None),
    cv: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateOut:
    return create_candidate_with_cv(
        db,
        current_user,
        requisition_id=requisition_id,
        full_name=full_name,
        email=email,
        phone=phone,
        applied_date=applied_date,
        upload=cv,
    )


@router.post("/candidates/{candidate_id}/cv", response_model=CandidateOut)
def post_candidate_cv(
    candidate_id: int,
    cv: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateOut:
    return replace_candidate_cv(db, current_user, candidate_id, cv)


@router.get("/candidates/{candidate_id}/cv")
def download_candidate_cv(
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FileResponse:
    path, filename, mime = open_candidate_cv(db, current_user, candidate_id)
    return FileResponse(path, media_type=mime, filename=filename)


@router.put("/candidates/{candidate_id}/skill-ticks", response_model=CandidateOut)
def put_skill_ticks(
    candidate_id: int,
    payload: SkillTickUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateOut:
    return set_skill_ticks(db, current_user, candidate_id, payload)


@router.patch("/candidates/{candidate_id}", response_model=CandidateOut)
def patch_candidate(
    candidate_id: int,
    payload: CandidateUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateOut:
    return update_candidate(db, current_user, candidate_id, payload)


@router.post("/candidates/{candidate_id}/scorecards", response_model=CandidateOut, status_code=201)
def post_scorecard(
    candidate_id: int,
    payload: ScorecardCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateOut:
    return add_scorecard(db, current_user, candidate_id, payload)


@router.post("/candidates/{candidate_id}/hire", response_model=HireResult)
def post_hire(
    candidate_id: int,
    payload: HireRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HireResult:
    return hire_candidate(db, current_user, candidate_id, payload)


@router.get("/onboarding-checklists", response_model=ChecklistPage)
def read_onboarding_checklists(
    employee_id: int | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChecklistPage:
    return list_onboarding_checklists(
        db, current_user, employee_id=employee_id, limit=limit, offset=offset
    )


@router.get("/offboarding-checklists", response_model=ChecklistPage)
def read_offboarding_checklists(
    employee_id: int | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChecklistPage:
    return list_offboarding_checklists(
        db, current_user, employee_id=employee_id, limit=limit, offset=offset
    )


@router.post("/onboarding-tasks/{task_id}/complete", response_model=ChecklistOut)
def post_complete_onboarding_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChecklistOut:
    return complete_onboarding_task(db, current_user, task_id)


@router.post("/offboarding-tasks/{task_id}/complete", response_model=ChecklistOut)
def post_complete_offboarding_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChecklistOut:
    return complete_offboarding_task(db, current_user, task_id)


@router.post("/onboarding-items/{item_id}/complete", response_model=ChecklistOut)
def post_complete_onboarding_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChecklistOut:
    return complete_onboarding_item(db, current_user, item_id)


@router.post("/offboarding-items/{item_id}/complete", response_model=ChecklistOut)
def post_complete_offboarding_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChecklistOut:
    return complete_offboarding_item(db, current_user, item_id)


@router.get("/performance/employees", response_model=PerformanceEmployeePage)
def read_performance_employees(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PerformanceEmployeePage:
    return list_scope_employees(db, current_user)


@router.get("/performance/goals", response_model=GoalPage)
def read_goals(
    review_period: str = Query(default=DEFAULT_PERIOD),
    employee_id: int | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> GoalPage:
    return list_goals(
        db,
        current_user,
        review_period=review_period,
        employee_id=employee_id,
        limit=limit,
        offset=offset,
    )


@router.post("/performance/goals", response_model=GoalPage, status_code=201)
def post_goal(
    payload: GoalCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> GoalPage:
    return create_goal(db, current_user, payload)


@router.patch("/performance/goals/{goal_id}", response_model=GoalOut)
def patch_goal(
    goal_id: int,
    payload: GoalUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> GoalOut:
    return update_goal(db, current_user, goal_id, payload)


@router.get("/performance/goals/{goal_id}/context", response_model=GoalContextOut)
def read_goal_context(
    goal_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> GoalContextOut:
    return get_goal_context(db, current_user, goal_id)


@router.get("/performance/reviews", response_model=ReviewPage)
def read_reviews(
    review_period: str = Query(default=DEFAULT_PERIOD),
    employee_id: int | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReviewPage:
    return list_reviews(
        db,
        current_user,
        review_period=review_period,
        employee_id=employee_id,
        limit=limit,
        offset=offset,
    )


@router.post("/performance/reviews", response_model=ReviewOut, status_code=201)
def post_review(
    payload: ReviewCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReviewOut:
    return create_review(db, current_user, payload)


@router.patch("/performance/reviews/{review_id}", response_model=ReviewOut)
def patch_review(
    review_id: int,
    payload: ReviewUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReviewOut:
    return update_review(db, current_user, review_id, payload)


@router.get("/performance/feedback-360", response_model=FeedbackPage)
def read_feedback_360(
    review_period: str = Query(default=DEFAULT_PERIOD),
    subject_employee_id: int | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FeedbackPage:
    return list_feedback(
        db,
        current_user,
        review_period=review_period,
        subject_employee_id=subject_employee_id,
        limit=limit,
        offset=offset,
    )


@router.post("/performance/feedback-360", response_model=FeedbackOut, status_code=201)
def post_feedback_360(
    payload: FeedbackCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FeedbackOut:
    return create_feedback(db, current_user, payload)
