"""
Module 2 (Person 2): Talent Acquisition & Development — Anchor Models.

TEAM CONTRACT:
- Anchor columns below (`Skill`, `PositionSkill`, `EmployeeSkill`, `JobRequisition`,
  `Candidate`, `PerformanceReview`) are queried read-only by Module 3 & Module 4.
- 2.2.1 adds InterviewScorecard and candidates.hired_employee_id.
  Anchor column names stay stable for Module 3 and Module 4.
- TODO (Person 2): Add domain sub-tables for 2.2.2–2.2.5:
    * OnboardingChecklist & OnboardingTask (2.2.2)
    * GoalOKR & Feedback360 (2.2.3)
    * CourseEnrollment (2.2.4)
    * CareerPath & SuccessionPlan (2.2.5)
"""

from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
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


class TrainingCourseSkill(Base):
    __tablename__ = "training_course_skills"

    course_id: Mapped[int] = mapped_column(
        ForeignKey("training_courses.id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id"), primary_key=True)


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
