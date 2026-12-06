"""
Module 2 (Person 2): Talent Acquisition & Development — Anchor Models.

TEAM CONTRACT:
- Anchor columns below (`Skill`, `PositionSkill`, `EmployeeSkill`, `JobRequisition`,
  `Candidate`, `PerformanceReview`) are queried read-only by Module 3 & Module 4.
- 2.2.1 adds InterviewScorecard and candidates.hired_employee_id.
  Anchor column names stay stable for Module 3 and Module 4.
- 2.2.2 adds onboarding and offboarding checklists. Employment status stays in Core HR.
- 2.2.3 adds GoalOKR and Feedback360. PerformanceReview anchor columns stay stable.
- TODO (Person 2): Add domain sub-tables for 2.2.4–2.2.5:
    * CourseEnrollment (2.2.4)
    * CareerPath & SuccessionPlan (2.2.5)
"""

from datetime import date, datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.enums import CandidateStage, RequisitionStatus


class Skill(Base):
    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="Technical", nullable=False)


class PositionSkill(Base):
    __tablename__ = "position_skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    position_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("positions.id"), nullable=False, index=True
    )
    skill_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("skills.id"), nullable=False, index=True
    )
    required_level: Mapped[int] = mapped_column(Integer, default=3, nullable=False)  # 1..5


class EmployeeSkill(Base):
    __tablename__ = "employee_skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    skill_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("skills.id"), nullable=False, index=True
    )
    proficiency_level: Mapped[int] = mapped_column(Integer, default=3, nullable=False)  # 1..5
    last_assessed_date: Mapped[date] = mapped_column(Date, nullable=False)


class TrainingCourse(Base):
    __tablename__ = "training_courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CoursePublication(Base):
    __tablename__ = "course_publications"

    course_id: Mapped[int] = mapped_column(
        ForeignKey("training_courses.id", ondelete="CASCADE"), primary_key=True
    )
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    review_note: Mapped[str | None] = mapped_column(Text)


class TrainingCourseSkill(Base):
    __tablename__ = "training_course_skills"

    course_id: Mapped[int] = mapped_column(
        ForeignKey("training_courses.id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id"), primary_key=True)


class TrainingCourseDetails(Base):
    __tablename__ = "training_course_details"

    course_id: Mapped[int] = mapped_column(
        ForeignKey("training_courses.id", ondelete="CASCADE"), primary_key=True
    )
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )
    description: Mapped[str | None] = mapped_column(Text)
    external_url: Mapped[str | None] = mapped_column(String(2048))


class CourseEnrollment(Base):
    __tablename__ = "course_enrollments"
    __table_args__ = (UniqueConstraint("employee_id", "course_id", name="uq_course_enrollment_employee_course"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), nullable=False)
    course_id: Mapped[int] = mapped_column(ForeignKey("training_courses.id"), nullable=False)
    enrolled_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    enrolled_on: Mapped[date] = mapped_column(Date, default=date.today, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="ENROLLED", nullable=False)


class CourseAssessment(Base):
    __tablename__ = "course_assessments"
    __table_args__ = (UniqueConstraint("course_id", "version", name="uq_course_assessment_version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("training_courses.id"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    passing_score: Mapped[int] = mapped_column(Integer, nullable=False)
    questions: Mapped[list[dict]] = mapped_column(JSON, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AssessmentAttempt(Base):
    __tablename__ = "assessment_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("course_enrollments.id"), nullable=False, index=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("course_assessments.id"), nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class CourseCertificatePolicy(Base):
    __tablename__ = "course_certificate_policies"

    course_id: Mapped[int] = mapped_column(
        ForeignKey("training_courses.id", ondelete="CASCADE"), primary_key=True
    )
    issuer: Mapped[str] = mapped_column(String(160), nullable=False)


class CompletionApproval(Base):
    __tablename__ = "completion_approvals"
    __table_args__ = (UniqueConstraint("certificate_reference", name="uq_completion_certificate_reference"),)

    enrollment_id: Mapped[int] = mapped_column(ForeignKey("course_enrollments.id"), primary_key=True)
    approved_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    approved_on: Mapped[date] = mapped_column(Date, nullable=False)
    levels: Mapped[list[dict]] = mapped_column(JSON, nullable=False)
    certificate_reference: Mapped[str | None] = mapped_column(String(40))
    certificate_issuer: Mapped[str | None] = mapped_column(String(160))
    recipient_name: Mapped[str] = mapped_column(String(255), nullable=False)
    course_title: Mapped[str] = mapped_column(String(160), nullable=False)


class CareerPath(Base):
    __tablename__ = "career_paths"
    __table_args__ = (
        UniqueConstraint("source_position_id", "target_position_id", name="uq_career_path_positions"),
        CheckConstraint("source_position_id <> target_position_id", name="ck_career_path_distinct_positions"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_position_id: Mapped[int] = mapped_column(ForeignKey("positions.id"), nullable=False)
    target_position_id: Mapped[int] = mapped_column(ForeignKey("positions.id"), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)


class SuccessionPlan(Base):
    __tablename__ = "succession_plans"

    position_id: Mapped[int] = mapped_column(ForeignKey("positions.id"), primary_key=True)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)


class SuccessionCandidate(Base):
    __tablename__ = "succession_candidates"
    __table_args__ = (UniqueConstraint("position_id", "priority", name="uq_succession_position_priority"),)

    position_id: Mapped[int] = mapped_column(ForeignKey("succession_plans.position_id", ondelete="CASCADE"), primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), primary_key=True)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    readiness: Mapped[str] = mapped_column(String(20), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)


class JobRequisition(Base):
    __tablename__ = "job_requisitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    req_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    department_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("departments.id"), nullable=False, index=True
    )
    position_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("positions.id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(32), default=RequisitionStatus.OPEN.value, nullable=False, index=True
    )
    openings: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    opened_date: Mapped[date] = mapped_column(Date, nullable=False)
    closed_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class Candidate(Base):
    __tablename__ = "candidates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    requisition_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("job_requisitions.id"), nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(140), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    stage: Mapped[str] = mapped_column(
        String(32), default=CandidateStage.APPLIED.value, nullable=False, index=True
    )
    match_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    resume_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    applied_date: Mapped[date] = mapped_column(Date, nullable=False)
    hired_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    hired_employee_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=True, index=True
    )
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    cv_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    cv_storage_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    cv_mime: Mapped[str | None] = mapped_column(String(120), nullable=True)
    score_source: Mapped[str | None] = mapped_column(String(16), nullable=True)


class PerformanceReview(Base):
    __tablename__ = "performance_reviews"
    __table_args__ = (
        UniqueConstraint("employee_id", "review_period", name="uq_performance_reviews_employee_period"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    review_period: Mapped[str] = mapped_column(String(24), nullable=False, index=True)  # e.g. 2026-H1
    reviewer_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=True
    )
    performance_score: Mapped[float] = mapped_column(Float, nullable=False)  # 1.0..5.0
    potential_score: Mapped[float] = mapped_column(Float, nullable=False)  # 1.0..5.0
    okr_completion_pct: Mapped[float] = mapped_column(Float, default=80.0, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)


class GoalOKR(Base):
    __tablename__ = "goal_okrs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    review_period: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    target_text: Mapped[str] = mapped_column(Text, nullable=False)
    metric_label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    metric_target: Mapped[float | None] = mapped_column(Float, nullable=True)
    metric_current: Mapped[float | None] = mapped_column(Float, nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    scope: Mapped[str] = mapped_column(String(16), default="PERSONAL", nullable=False, index=True)
    shared_group_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    progress_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="OPEN", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class Feedback360(Base):
    __tablename__ = "feedback_360"
    __table_args__ = (
        UniqueConstraint(
            "subject_employee_id",
            "author_employee_id",
            "review_period",
            name="uq_feedback_360_subject_author_period",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    subject_employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    author_employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    review_period: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    relationship: Mapped[str] = mapped_column(String(16), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class InterviewScorecard(Base):
    """Interviewer notes captured while a candidate is in INTERVIEW or OFFER."""

    __tablename__ = "interview_scorecards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    candidate_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("candidates.id"), nullable=False, index=True
    )
    interviewer_employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class OnboardingChecklist(Base):
    """Department coordination opened when a candidate is hired. Does not change employment status."""

    __tablename__ = "onboarding_checklists"
    __table_args__ = (UniqueConstraint("employee_id", name="uq_onboarding_checklists_employee_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(16), default="OPEN", nullable=False, index=True)
    workflow_request_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("workflow_requests.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class OnboardingTask(Base):
    __tablename__ = "onboarding_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    checklist_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("onboarding_checklists.id", ondelete="CASCADE"), nullable=False, index=True
    )
    owner_group: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    assignee_employee_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(16), default="OPEN", nullable=False, index=True)
    completed_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OnboardingTaskItem(Base):
    """Coordination step under an onboarding task. No documents or employment fields."""

    __tablename__ = "onboarding_task_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("onboarding_tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="OPEN", nullable=False, index=True)
    completed_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OffboardingChecklist(Base):
    """Department coordination opened after Core HR starts offboarding."""

    __tablename__ = "offboarding_checklists"
    __table_args__ = (UniqueConstraint("employee_id", name="uq_offboarding_checklists_employee_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(16), default="OPEN", nullable=False, index=True)
    workflow_request_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("workflow_requests.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class OffboardingTask(Base):
    __tablename__ = "offboarding_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    checklist_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("offboarding_checklists.id", ondelete="CASCADE"), nullable=False, index=True
    )
    owner_group: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    assignee_employee_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(16), default="OPEN", nullable=False, index=True)
    completed_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OffboardingTaskItem(Base):
    """Coordination step under an offboarding task. No documents or employment fields."""

    __tablename__ = "offboarding_task_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("offboarding_tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="OPEN", nullable=False, index=True)
    completed_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
