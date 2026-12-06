from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.enums import EmploymentStatus

from app.modules.auth.models import User
from app.modules.core_hr.access import is_hr_admin, is_manager, is_self
from app.modules.core_hr.models import Department, Employee, Position
from app.modules.talent.learning_schemas import (
    CourseDetailsUpdate,
    EmployeeLearningProfile,
    LearningEnrollment,
    LearningCourse,
    LearningSkill,
    SkillRequirementProgress,
)
from app.modules.talent.models import (
    CourseCertificatePolicy,
    CourseEnrollment,
    CoursePublication,
    EmployeeSkill,
    PositionSkill,
    Skill,
    TrainingCourse,
    TrainingCourseDetails,
    TrainingCourseSkill,
)


def list_learning_courses(db: Session, user: User | None = None) -> list[LearningCourse]:
    courses = _learning_courses(db)
    if user is None:
        return courses
    manager = db.get(Employee, user.employee_id) if is_manager(user) and user.employee_id else None
    for course in courses:
        course.can_edit_assessment = is_hr_admin(user) or (
            manager is not None and course.department_id is not None and manager.department_id == course.department_id
        )
    return courses


def _learning_courses(db: Session, *, course_id: int | None = None) -> list[LearningCourse]:
    query = (
        select(TrainingCourse, Skill, TrainingCourseDetails, Department.name, CourseCertificatePolicy.issuer)
        .outerjoin(CourseCertificatePolicy, CourseCertificatePolicy.course_id == TrainingCourse.id)
        .outerjoin(TrainingCourseDetails, TrainingCourseDetails.course_id == TrainingCourse.id)
        .outerjoin(Department, Department.id == TrainingCourseDetails.department_id)
        .outerjoin(TrainingCourseSkill, TrainingCourseSkill.course_id == TrainingCourse.id)
        .outerjoin(Skill, Skill.id == TrainingCourseSkill.skill_id)
        .order_by(TrainingCourse.title, TrainingCourse.id, Skill.name)
    )
    courses: dict[int, LearningCourse] = {}
    query = query.where(TrainingCourse.id == course_id) if course_id is not None else query.where(TrainingCourse.is_active.is_(True))
    for course, skill, details, department_name, issuer in db.execute(query):
        if course.id not in courses:
            courses[course.id] = LearningCourse(
                id=course.id,
                code=course.code,
                title=course.title,
                skills=[],
                department_id=details.department_id if details else None,
                department_name=department_name,
                certificate_issuer=issuer,
                description=details.description if details else None,
                external_url=details.external_url if details else None,
            )
        if skill is not None:
            courses[course.id].skills.append(LearningSkill(id=skill.id, name=skill.name))
    return list(courses.values())


def get_scoped_learning_employee(db: Session, user: User, employee_id: int) -> Employee:
    scope = select(Employee).where(Employee.id == employee_id)
    if not is_hr_admin(user) and not is_self(user, employee_id):
        if not is_manager(user) or user.employee_id is None:
            raise HTTPException(status_code=404, detail="Employee not found in your learning scope.")
        scope = scope.where(Employee.manager_id == user.employee_id)

    employee = db.scalar(scope)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found in your learning scope.")

    return employee


def get_employee_learning_profile(db: Session, user: User, employee_id: int) -> EmployeeLearningProfile:
    employee = get_scoped_learning_employee(db, user, employee_id)
    position = db.get(Position, employee.position_id) if employee.position_id is not None else None
    if position is None:
        return EmployeeLearningProfile(position_title=None, requirements=[])

    return get_position_learning_profile(db, employee.id, position)


def get_position_learning_profile(db: Session, employee_id: int, position: Position) -> EmployeeLearningProfile:
    required_skills = select(PositionSkill.skill_id).where(PositionSkill.position_id == position.id)
    assessments = db.scalars(
        select(EmployeeSkill)
        .where(EmployeeSkill.employee_id == employee_id, EmployeeSkill.skill_id.in_(required_skills))
        .order_by(EmployeeSkill.last_assessed_date.desc(), EmployeeSkill.id.desc())
    )
    latest: dict[int, EmployeeSkill] = {}
    for assessment in assessments:
        latest.setdefault(assessment.skill_id, assessment)

    course_matches: dict[int, list[int]] = {}
    for course in list_learning_courses(db):
        for skill in course.skills:
            course_matches.setdefault(skill.id, []).append(course.id)

    requirements = db.execute(
        select(Skill, PositionSkill.required_level)
        .join(PositionSkill, PositionSkill.skill_id == Skill.id)
        .where(PositionSkill.position_id == position.id)
        .order_by(Skill.name)
    )
    items = []
    for skill, required_level in requirements:
        assessed = latest.get(skill.id)
        level = assessed.proficiency_level if assessed else None
        gap = max(0, required_level - level) if level is not None else None
        items.append(
            SkillRequirementProgress(
                skill=LearningSkill(id=skill.id, name=skill.name),
                required_level=required_level,
                assessed_level=level,
                last_assessed_date=assessed.last_assessed_date if assessed else None,
                gap=gap,
                course_ids=course_matches.get(skill.id, []) if gap != 0 else [],
            )
        )
    return EmployeeLearningProfile(position_title=position.title, requirements=items)

def update_course_details(db: Session, user: User, course_id: int, payload: CourseDetailsUpdate) -> LearningCourse:
    if not is_hr_admin(user):
        raise HTTPException(status_code=403, detail="Only HR can edit course details.")
    if db.get(TrainingCourse, course_id) is None:
        raise HTTPException(status_code=404, detail="Course not found.")
    publication = db.get(CoursePublication, course_id)
    if publication is not None and publication.status != "PUBLISHED":
        raise HTTPException(status_code=409, detail="Edit this course in Course authoring.")
    if payload.department_id is not None and db.get(Department, payload.department_id) is None:
        raise HTTPException(status_code=422, detail="Department not found.")
    details = db.get(TrainingCourseDetails, course_id)
    if details is None:
        details = TrainingCourseDetails(course_id=course_id)
        db.add(details)
    details.department_id = payload.department_id
    details.description = (payload.description or "").strip() or None
    details.external_url = str(payload.external_url) if payload.external_url else None
    if "certificate_issuer" in payload.model_fields_set:
        issuer = (payload.certificate_issuer or "").strip()
        policy = db.get(CourseCertificatePolicy, course_id)
        if issuer and policy:
            policy.issuer = issuer
        elif issuer:
            db.add(CourseCertificatePolicy(course_id=course_id, issuer=issuer))
        elif policy:
            db.delete(policy)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Course details changed. Reload and try again.") from exc
    return _learning_courses(db, course_id=course_id)[0]


def list_enrollments(db: Session, user: User, employee_id: int) -> list[LearningEnrollment]:
    get_scoped_learning_employee(db, user, employee_id)
    rows = db.execute(
        select(CourseEnrollment, TrainingCourse.title)
        .join(TrainingCourse, TrainingCourse.id == CourseEnrollment.course_id)
        .where(CourseEnrollment.employee_id == employee_id)
        .order_by(CourseEnrollment.enrolled_on.desc(), CourseEnrollment.id.desc())
    )
    return [_enrollment_out(enrollment, title) for enrollment, title in rows]


def _enrollment_out(enrollment: CourseEnrollment, title: str) -> LearningEnrollment:
    return LearningEnrollment(
        id=enrollment.id,
        course_id=enrollment.course_id,
        course_title=title,
        enrolled_on=enrollment.enrolled_on,
        status=enrollment.status,
    )


def enroll_employee(db: Session, user: User, employee_id: int, course_id: int) -> LearningEnrollment:
    employee = get_scoped_learning_employee(db, user, employee_id)
    if employee.status == EmploymentStatus.TERMINATED.value:
        raise HTTPException(status_code=409, detail="A former employee cannot enroll in a course.")
    course = db.get(TrainingCourse, course_id)
    if course is None or not course.is_active:
        raise HTTPException(status_code=404, detail="Active course not found.")
    enrollment = CourseEnrollment(employee_id=employee.id, course_id=course.id, enrolled_by_user_id=user.id)
    db.add(enrollment)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        existing = db.scalar(select(CourseEnrollment.id).where(
            CourseEnrollment.employee_id == employee_id, CourseEnrollment.course_id == course_id
        ))
        if existing is None:
            raise
        raise HTTPException(status_code=409, detail="This employee is already enrolled in the course.") from exc
    return _enrollment_out(enrollment, course.title)
