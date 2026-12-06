from fastapi import HTTPException
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.core_hr.access import is_hr_admin, is_manager
from app.modules.core_hr.models import Department, Employee
from app.modules.talent.course_authoring_schemas import (
    AuthoredCourse,
    CourseAuthoringInput,
    CourseAuthoringUpdate,
    CourseDecision,
)
from app.modules.talent.learning_schemas import LearningSkill
from app.modules.talent.learning_service import _learning_courses
from app.modules.talent.models import (
    CourseCertificatePolicy,
    CoursePublication,
    Skill,
    TrainingCourse,
    TrainingCourseDetails,
    TrainingCourseSkill,
)


def _manager_department(db: Session, user: User) -> int | None:
    manager = db.get(Employee, user.employee_id) if is_manager(user) and user.employee_id else None
    return manager.department_id if manager is not None else None


def _require_author(db: Session, user: User) -> int | None:
    if is_hr_admin(user):
        return None
    department_id = _manager_department(db, user)
    if department_id is None:
        raise HTTPException(403, "Only HR and department managers can prepare courses.")
    return department_id


def _authored_course(db: Session, publication: CoursePublication) -> AuthoredCourse:
    course = _learning_courses(db, course_id=publication.course_id)[0]
    return AuthoredCourse(
        **course.model_dump(exclude={"can_edit_assessment"}),
        can_edit_assessment=True,
        status=publication.status,
        revision=publication.revision,
        review_note=publication.review_note,
    )


def _scoped_publication(db: Session, user: User, course_id: int) -> CoursePublication:
    department_id = _require_author(db, user)
    query = select(CoursePublication).where(CoursePublication.course_id == course_id)
    if department_id is not None:
        query = query.join(TrainingCourseDetails, TrainingCourseDetails.course_id == CoursePublication.course_id).where(TrainingCourseDetails.department_id == department_id)
    publication = db.scalar(query)
    if publication is None:
        raise HTTPException(404, "Course draft not found.")
    return publication


def list_authored_courses(db: Session, user: User) -> list[AuthoredCourse]:
    department_id = _require_author(db, user)
    query = select(CoursePublication).where(CoursePublication.status != "PUBLISHED")
    if department_id is not None:
        query = query.join(TrainingCourseDetails, TrainingCourseDetails.course_id == CoursePublication.course_id).where(TrainingCourseDetails.department_id == department_id)
    return [_authored_course(db, row) for row in db.scalars(query.order_by(CoursePublication.course_id.desc()))]


def list_authoring_skills(db: Session, user: User) -> list[LearningSkill]:
    _require_author(db, user)
    return [LearningSkill(id=skill.id, name=skill.name) for skill in db.scalars(select(Skill).order_by(Skill.name))]


def _apply_details(
    db: Session, user: User, course: TrainingCourse, department_id: int | None, payload: CourseAuthoringInput
) -> None:
    if department_id is not None:
        if payload.department_id is not None and payload.department_id != department_id:
            raise HTTPException(403, "Managers can only prepare courses for their own department.")
    else:
        department_id = payload.department_id
    if department_id is not None and db.get(Department, department_id) is None:
        raise HTTPException(422, "Department not found.")
    if not is_hr_admin(user) and payload.certificate_issuer:
        raise HTTPException(403, "Only HR can set the certificate issuer.")

    skill_ids = set(payload.skill_ids)
    existing = set(db.scalars(select(Skill.id).where(Skill.id.in_(skill_ids))))
    if existing != skill_ids or len(skill_ids) != len(payload.skill_ids):
        raise HTTPException(422, "Select distinct skills from the catalogue.")

    code = payload.code.upper()
    duplicate = db.scalar(select(TrainingCourse.id).where(
        func.upper(TrainingCourse.code) == code, TrainingCourse.id != course.id
    ))
    if duplicate is not None:
        raise HTTPException(409, "A course with this code already exists.")

    course.code = code
    course.title = payload.title
    details = db.get(TrainingCourseDetails, course.id)
    if details is None:
        details = TrainingCourseDetails(course_id=course.id)
        db.add(details)
    details.department_id = department_id
    details.description = (payload.description or "").strip() or None
    details.external_url = str(payload.external_url) if payload.external_url else None

    if is_hr_admin(user) and "certificate_issuer" in payload.model_fields_set:
        issuer = (payload.certificate_issuer or "").strip()
        policy = db.get(CourseCertificatePolicy, course.id)
        if issuer:
            if policy is not None:
                policy.issuer = issuer
            else:
                db.add(CourseCertificatePolicy(course_id=course.id, issuer=issuer))
        elif policy is not None:
            db.delete(policy)

    db.execute(delete(TrainingCourseSkill).where(TrainingCourseSkill.course_id == course.id))
    db.add_all(TrainingCourseSkill(course_id=course.id, skill_id=skill_id) for skill_id in skill_ids)


def _commit_details(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Course code or details conflict with another update. Reload and try again.") from exc


def create_course_draft(db: Session, user: User, payload: CourseAuthoringInput) -> AuthoredCourse:
    department_id = _require_author(db, user)
    course = TrainingCourse(code=payload.code.upper(), title=payload.title, is_active=False)
    db.add(course)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "A course with this code already exists.") from exc
    publication = CoursePublication(course_id=course.id, created_by_user_id=user.id, status="DRAFT", revision=1)
    db.add(publication)
    _apply_details(db, user, course, department_id, payload)
    _commit_details(db)
    return _authored_course(db, publication)


def _change_revision(db: Session, publication: CoursePublication, revision: int, **values: str | None) -> None:
    changed = db.execute(update(CoursePublication).where(
        CoursePublication.course_id == publication.course_id,
        CoursePublication.status == publication.status,
        CoursePublication.revision == revision,
    ).values(revision=CoursePublication.revision + 1, **values))
    if changed.rowcount != 1:
        raise HTTPException(409, "The course changed. Reload it before continuing.")


def update_course_draft(db: Session, user: User, course_id: int, payload: CourseAuthoringUpdate) -> AuthoredCourse:
    publication = _scoped_publication(db, user, course_id)
    statuses = {"DRAFT", "RETURNED", "PENDING_REVIEW"} if is_hr_admin(user) else {"DRAFT", "RETURNED"}
    if publication.status not in statuses:
        raise HTTPException(409, "This course is not open for editing.")
    _change_revision(db, publication, payload.revision)
    course = db.get(TrainingCourse, course_id)
    _apply_details(db, user, course, _manager_department(db, user), payload)
    _commit_details(db)
    return _authored_course(db, publication)


def decide_course(db: Session, user: User, course_id: int, payload: CourseDecision) -> AuthoredCourse:
    publication = _scoped_publication(db, user, course_id)
    note = (payload.note or "").strip() or None
    if payload.action == "SUBMIT":
        if publication.status not in {"DRAFT", "RETURNED"}:
            raise HTTPException(409, "Only drafts and returned courses can be submitted.")
        next_status = "PENDING_REVIEW"
    else:
        if not is_hr_admin(user):
            raise HTTPException(403, "Only HR can publish or return a course.")
        if payload.action == "RETURN":
            if publication.status != "PENDING_REVIEW":
                raise HTTPException(409, "Only a course under review can be returned.")
            if note is None:
                raise HTTPException(422, "Add a note explaining what needs to change.")
            next_status = "RETURNED"
        else:
            if publication.status not in {"DRAFT", "RETURNED", "PENDING_REVIEW"}:
                raise HTTPException(409, "This course has already been published.")
            next_status = "PUBLISHED"

    _change_revision(db, publication, payload.revision, status=next_status,
                     review_note=note if next_status == "RETURNED" else None)
    if next_status == "PUBLISHED":
        db.get(TrainingCourse, course_id).is_active = True
    db.commit()
    return _authored_course(db, publication)
