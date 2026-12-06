from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.enums import EmploymentStatus
from app.modules.auth.models import User
from app.modules.core_hr.access import is_hr_admin, is_manager
from app.modules.core_hr.models import Employee
from app.modules.talent.assessment_schemas import (
    AssessmentDraft, AssessmentDraftInput, AssessmentEditor, AssessmentQuestion,
    AssessmentResult, AssessmentSubmission, PublishedAssessment,
)
from app.modules.talent.learning_service import get_scoped_learning_employee
from app.modules.talent.models import (
    AssessmentAttempt, CourseAssessment, CourseEnrollment, CoursePublication, TrainingCourse, TrainingCourseDetails,
)


def _require_course_editor(db: Session, user: User, course_id: int) -> None:
    course = db.get(TrainingCourse, course_id)
    publication = db.get(CoursePublication, course_id)
    if course is None or (not course.is_active and publication is None):
        raise HTTPException(404, "Course not found.")
    if is_hr_admin(user):
        return
    details = db.get(TrainingCourseDetails, course_id)
    employee = db.get(Employee, user.employee_id) if is_manager(user) and user.employee_id else None
    if details is None or details.department_id is None or employee is None or employee.department_id != details.department_id:
        raise HTTPException(403, "Only HR or a manager in the responsible department can prepare this assessment.")


def _latest_published(db: Session, course_id: int) -> CourseAssessment | None:
    return db.scalar(select(CourseAssessment).where(
        CourseAssessment.course_id == course_id, CourseAssessment.published_at.is_not(None)
    ).order_by(CourseAssessment.version.desc()).limit(1))


def _draft(db: Session, course_id: int) -> CourseAssessment | None:
    return db.scalar(select(CourseAssessment).where(
        CourseAssessment.course_id == course_id, CourseAssessment.published_at.is_(None)
    ))


def read_assessment_editor(db: Session, user: User, course_id: int) -> AssessmentEditor:
    _require_course_editor(db, user, course_id)
    draft = _draft(db, course_id)
    published = _latest_published(db, course_id)
    return AssessmentEditor(
        draft=AssessmentDraft(
            version=draft.version, revision=draft.revision,
            passing_score=draft.passing_score, questions=draft.questions,
        ) if draft else None,
        published_version=published.version if published else None,
    )


def save_assessment_draft(db: Session, user: User, course_id: int, payload: AssessmentDraftInput) -> AssessmentEditor:
    _require_course_editor(db, user, course_id)
    questions = [question.model_dump() for question in payload.questions]
    draft = _draft(db, course_id)
    if draft is None and payload.revision is None and payload.version is None:
        published = _latest_published(db, course_id)
        db.add(CourseAssessment(
            course_id=course_id, version=published.version + 1 if published else 1,
            revision=1, passing_score=payload.passing_score, questions=questions,
        ))
    elif draft is not None and draft.version == payload.version and payload.revision is not None:
        changed = db.execute(update(CourseAssessment).where(
            CourseAssessment.id == draft.id,
            CourseAssessment.revision == payload.revision,
            CourseAssessment.published_at.is_(None),
        ).values(
            questions=questions, passing_score=payload.passing_score, revision=CourseAssessment.revision + 1
        ))
        if changed.rowcount != 1:
            raise HTTPException(409, "The draft changed. Reload it before editing.")
    else:
        raise HTTPException(409, "The draft changed. Reload it before editing.")
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "The draft changed. Reload it before editing.") from exc
    return read_assessment_editor(db, user, course_id)


def publish_assessment(db: Session, user: User, course_id: int, version: int, revision: int) -> AssessmentEditor:
    if not is_hr_admin(user):
        raise HTTPException(403, "Only HR can publish an assessment.")
    _require_course_editor(db, user, course_id)
    if not db.get(TrainingCourse, course_id).is_active:
        raise HTTPException(409, "Publish the course before publishing its assessment.")
    draft = _draft(db, course_id)
    if draft is None or draft.version != version:
        raise HTTPException(409, "That draft is no longer available. Reload before publishing.")
    changed = db.execute(update(CourseAssessment).where(
        CourseAssessment.id == draft.id,
        CourseAssessment.revision == revision,
        CourseAssessment.published_at.is_(None),
    ).values(published_at=datetime.now(timezone.utc)))
    if changed.rowcount != 1:
        raise HTTPException(409, "The draft changed. Reload it before publishing.")
    db.commit()
    return read_assessment_editor(db, user, course_id)


def _own_enrollment(db: Session, user: User, enrollment_id: int) -> CourseEnrollment:
    employee = db.get(Employee, user.employee_id) if user.employee_id else None
    enrollment = db.get(CourseEnrollment, enrollment_id)
    if employee is None or enrollment is None or enrollment.employee_id != employee.id:
        raise HTTPException(404, "Enrollment not found.")
    if employee.status == EmploymentStatus.TERMINATED.value:
        raise HTTPException(403, "This employee cannot take assessments.")
    return enrollment


def read_published_assessment(db: Session, user: User, enrollment_id: int) -> PublishedAssessment | None:
    enrollment = _own_enrollment(db, user, enrollment_id)
    assessment = _latest_published(db, enrollment.course_id)
    if assessment is None or enrollment.status != "ENROLLED":
        return None
    return PublishedAssessment(
        id=assessment.id, version=assessment.version, passing_score=assessment.passing_score,
        questions=[AssessmentQuestion(prompt=q["prompt"], options=q["options"]) for q in assessment.questions],
    )


def _result(attempt: AssessmentAttempt, assessment: CourseAssessment) -> AssessmentResult:
    return AssessmentResult(
        id=attempt.id, version=assessment.version, correct_count=attempt.correct_count,
        question_count=len(assessment.questions), passing_score=assessment.passing_score,
        passed=attempt.passed, submitted_at=attempt.submitted_at,
    )


def list_assessment_results(db: Session, user: User, employee_id: int, enrollment_id: int) -> list[AssessmentResult]:
    get_scoped_learning_employee(db, user, employee_id)
    enrollment = db.get(CourseEnrollment, enrollment_id)
    if enrollment is None or enrollment.employee_id != employee_id:
        raise HTTPException(404, "Enrollment not found.")
    rows = db.execute(select(AssessmentAttempt, CourseAssessment)
        .join(CourseAssessment, CourseAssessment.id == AssessmentAttempt.assessment_id)
        .where(AssessmentAttempt.enrollment_id == enrollment_id)
        .order_by(AssessmentAttempt.submitted_at.desc(), AssessmentAttempt.id.desc()))
    return [_result(attempt, assessment) for attempt, assessment in rows]


def submit_assessment(db: Session, user: User, enrollment_id: int, payload: AssessmentSubmission) -> AssessmentResult:
    enrollment = _own_enrollment(db, user, enrollment_id)
    submission_id = str(payload.submission_id)
    existing = db.get(AssessmentAttempt, submission_id)
    if existing is not None:
        if existing.enrollment_id != enrollment_id or existing.assessment_id != payload.assessment_id:
            raise HTTPException(409, "Submission ID is already in use.")
        return _result(existing, db.get(CourseAssessment, existing.assessment_id))

    assessment = db.get(CourseAssessment, payload.assessment_id)
    if assessment is None or assessment.course_id != enrollment.course_id or assessment.published_at is None:
        raise HTTPException(404, "Published assessment not found.")
    latest = _latest_published(db, enrollment.course_id)
    if latest is None or assessment.id != latest.id:
        raise HTTPException(409, "A new version was published. Reload before taking the assessment.")
    questions = assessment.questions
    if len(payload.answers) != len(questions) or any(
        answer < 0 or answer >= len(q["options"]) for answer, q in zip(payload.answers, questions)
    ):
        raise HTTPException(422, "Select one answer for every question.")
    correct_count = sum(answer == q["correct_option"] for answer, q in zip(payload.answers, questions))
    passed = correct_count * 100 >= assessment.passing_score * len(questions)

    changed = db.execute(update(CourseEnrollment).where(
        CourseEnrollment.id == enrollment_id, CourseEnrollment.status == "ENROLLED"
    ).values(status="COMPLETED" if passed else "ENROLLED"))
    if changed.rowcount != 1:
        existing = db.get(AssessmentAttempt, submission_id)
        if existing is not None and existing.enrollment_id == enrollment_id and existing.assessment_id == assessment.id:
            return _result(existing, assessment)
        raise HTTPException(409, "This enrollment is already complete.")

    attempt = AssessmentAttempt(
        id=submission_id, enrollment_id=enrollment_id, assessment_id=assessment.id,
        correct_count=correct_count, passed=passed,
    )
    db.add(attempt)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        existing = db.get(AssessmentAttempt, submission_id)
        if existing is not None and existing.enrollment_id == enrollment_id and existing.assessment_id == assessment.id:
            return _result(existing, assessment)
        raise HTTPException(409, "The submission could not be saved. Reload and try again.") from exc
    return _result(attempt, assessment)
