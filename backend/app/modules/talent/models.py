"""
Module 2 (Person 2): Talent Acquisition & Development — Anchor Models.

TEAM CONTRACT:
- Anchor columns below (`Skill`, `PositionSkill`, `EmployeeSkill`, `JobRequisition`,
  `Candidate`, `PerformanceReview`) are queried read-only by Module 3 & Module 4.
- TODO (Person 2 - Stage 1): Add domain sub-tables here as you build features 2.2.1–2.2.5:
    * InterviewScorecard (2.2.1)
    * OnboardingChecklist & OnboardingTask (2.2.2)
    * GoalOKR & Feedback360 (2.2.3)
    * TrainingCourse & CourseEnrollment (2.2.4)
    * CareerPath & SuccessionPlan (2.2.5)
"""

from datetime import date

from sqlalchemy import Date, Float, ForeignKey, Integer, String, Text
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
