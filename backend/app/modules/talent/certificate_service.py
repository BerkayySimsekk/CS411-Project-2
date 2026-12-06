from datetime import date
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.core_hr.access import can_approve_for_employee, is_self
from app.modules.core_hr.models import Employee
from app.modules.talent.certificate_schemas import (
    CertificateInfo,
    CompletionApprovalInput,
    CompletionReview,
    ReviewedSkill,
)
from app.modules.talent.learning_schemas import LearningSkill
from app.modules.talent.learning_service import get_scoped_learning_employee
from app.modules.talent.models import (
    CompletionApproval,
    CourseCertificatePolicy,
    CourseEnrollment,
    EmployeeSkill,
    Skill,
    TrainingCourse,
    TrainingCourseSkill,
)


def _review_scope(db: Session, user: User, employee_id: int, enrollment_id: int) -> tuple[Employee, CourseEnrollment]:
    employee = get_scoped_learning_employee(db, user, employee_id)
    enrollment = db.get(CourseEnrollment, enrollment_id)
    if enrollment is None or enrollment.employee_id != employee_id:
        raise HTTPException(404, "Enrollment not found.")
    return employee, enrollment


def _can_review(db: Session, user: User, employee: Employee) -> bool:
    return not is_self(user, employee.id) and can_approve_for_employee(db, user, employee)


def _course_skills(db: Session, course_id: int) -> dict[int, str]:
    return dict(db.execute(
        select(Skill.id, Skill.name)
        .join(TrainingCourseSkill, TrainingCourseSkill.skill_id == Skill.id)
        .where(TrainingCourseSkill.course_id == course_id)
        .order_by(Skill.name)
    ).all())


def _result(
    approval: CompletionApproval | None, *, skills: dict[int, str] | None = None
) -> CompletionReview:
    certificate = None
    if approval and approval.certificate_reference and approval.certificate_issuer:
        certificate = CertificateInfo(
            reference=approval.certificate_reference,
            issuer=approval.certificate_issuer,
            issued_on=approval.approved_on,
        )
    return CompletionReview(
        can_approve=skills is not None and approval is None,
        skills=[LearningSkill(id=skill_id, name=name) for skill_id, name in (skills or {}).items()],
        approved_on=approval.approved_on if approval else None,
        levels=[ReviewedSkill.model_validate(item) for item in approval.levels] if approval else [],
        certificate=certificate,
    )


def read_completion_review(db: Session, user: User, employee_id: int, enrollment_id: int) -> CompletionReview:
    employee, enrollment = _review_scope(db, user, employee_id, enrollment_id)
    approval = db.get(CompletionApproval, enrollment_id)
    if approval is None and enrollment.status == "COMPLETED" and _can_review(db, user, employee):
        return _result(None, skills=_course_skills(db, enrollment.course_id))
    return _result(approval)


def approve_completion(
    db: Session, user: User, employee_id: int, enrollment_id: int, payload: CompletionApprovalInput
) -> CompletionReview:
    employee, enrollment = _review_scope(db, user, employee_id, enrollment_id)
    if not _can_review(db, user, employee):
        raise HTTPException(403, "Only the employee's direct manager or another HR administrator can approve.")

    locked = db.execute(update(CourseEnrollment).where(
        CourseEnrollment.id == enrollment_id, CourseEnrollment.status == "COMPLETED"
    ).values(status="COMPLETED"))
    if locked.rowcount != 1:
        raise HTTPException(409, "The employee must pass the assessment first.")
    existing = db.get(CompletionApproval, enrollment_id)
    if existing:
        return _result(existing)

    skills = _course_skills(db, enrollment.course_id)
    levels = {item.skill_id: item.level for item in payload.levels}
    if set(levels) != set(skills) or len(levels) != len(payload.levels):
        raise HTTPException(422, "Provide one verified level for each skill linked to this course.")

    today = date.today()
    if levels:
        db.execute(select(Employee.id).where(Employee.id == employee_id).with_for_update())
        latest: dict[int, EmployeeSkill] = {}
        for assessment in db.scalars(select(EmployeeSkill).where(
            EmployeeSkill.employee_id == employee_id, EmployeeSkill.skill_id.in_(levels)
        ).order_by(EmployeeSkill.last_assessed_date.desc(), EmployeeSkill.id.desc())):
            latest.setdefault(assessment.skill_id, assessment)

        for skill_id, level in levels.items():
            prior = latest.get(skill_id)
            if prior is None or (prior.last_assessed_date <= today and level >= prior.proficiency_level):
                db.add(EmployeeSkill(
                    employee_id=employee_id, skill_id=skill_id,
                    proficiency_level=level, last_assessed_date=today,
                ))

    policy = db.get(CourseCertificatePolicy, enrollment.course_id)
    issuer = policy.issuer if policy else None
    course = db.get(TrainingCourse, enrollment.course_id)
    approval = CompletionApproval(
        enrollment_id=enrollment_id,
        approved_by_user_id=user.id,
        approved_on=today,
        levels=[{"skill_id": skill_id, "name": skills[skill_id], "level": level} for skill_id, level in levels.items()],
        certificate_reference=f"EHRM-{uuid4().hex.upper()}" if issuer else None,
        certificate_issuer=issuer,
        recipient_name=f"{employee.first_name} {employee.last_name}",
        course_title=course.title,
    )
    db.add(approval)
    db.commit()
    return _result(approval)


def get_authorized_certificate(
    db: Session, user: User, employee_id: int, enrollment_id: int
) -> CompletionApproval:
    _review_scope(db, user, employee_id, enrollment_id)
    approval = db.get(CompletionApproval, enrollment_id)
    if approval is None or approval.certificate_reference is None:
        raise HTTPException(404, "Certificate not available.")
    return approval
