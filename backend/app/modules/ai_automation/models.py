"""
Module 4 (Person 4): AI-Powered HR Experience & Process Automation — Anchor Models.

TEAM CONTRACT:
- `WorkflowRequest` backs `app/core/workflow_hook.py` so Modules 1 & 2 can submit
  approvals safely on Day 1.
- TODO (Person 4 - Stage 1): Extend & add domain sub-tables as you build features 4.2.1–4.2.4:
    * ChatSession & ChatMessage (4.2.1 HR Copilot)
    * WorkflowDefinition, WorkflowStepLog & Notification (4.2.2 Automation Engine)
"""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.enums import SentimentLabel, WorkflowStatus


class PolicyDocument(Base):
    __tablename__ = "policy_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    content_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class WorkflowRequest(Base):
    __tablename__ = "workflow_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    request_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    requester_employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    approver_employee_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=WorkflowStatus.PENDING.value, nullable=False, index=True
    )
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class TrainingRecommendation(Base):
    __tablename__ = "training_recommendations"
    __table_args__ = (
        UniqueConstraint("employee_id", "course_id", name="uq_training_recommendation_employee_course"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), nullable=False, index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("training_courses.id"), nullable=False)
    course_title: Mapped[str] = mapped_column(String(160), nullable=False)
    skill_gaps: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="PENDING", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DecisionRecommendation(Base):
    __tablename__ = "decision_recommendations"
    __table_args__ = (
        UniqueConstraint("kind", "subject_id", "fingerprint", name="uq_decision_recommendation_snapshot"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    subject_id: Mapped[int] = mapped_column(Integer, nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    findings: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="PENDING", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OnboardingReview(Base):
    __tablename__ = "onboarding_reviews"

    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidates.id"), primary_key=True
    )
    workflow_request_id: Mapped[int] = mapped_column(
        ForeignKey("workflow_requests.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    assignee_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    document_id: Mapped[int | None] = mapped_column(
        ForeignKey("employee_documents.id", ondelete="SET NULL"), nullable=True
    )


class LeaveDecisionNotification(Base):
    __tablename__ = "leave_decision_notifications"
    __table_args__ = (
        UniqueConstraint("leave_request_id", name="uq_leave_decision_notifications_leave_request_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recipient_employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    leave_request_id: Mapped[int] = mapped_column(
        ForeignKey("leave_requests.id", ondelete="CASCADE"), nullable=False
    )
    message: Mapped[str] = mapped_column(String(250), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PulseSurvey(Base):
    __tablename__ = "pulse_surveys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    question: Mapped[str] = mapped_column(String(400), nullable=False)
    published_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class PulseSurveyResponse(Base):
    __tablename__ = "pulse_survey_responses"
    __table_args__ = (
        UniqueConstraint("survey_id", "employee_id", name="uq_pulse_response_survey_employee"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    survey_id: Mapped[int | None] = mapped_column(
        ForeignKey("pulse_surveys.id", name="fk_pulse_survey_response_survey"), nullable=True
    )
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    department_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("departments.id"), nullable=False, index=True
    )
    survey_title: Mapped[str] = mapped_column(String(140), nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)  # 1..5
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    sentiment_label: Mapped[str] = mapped_column(
        String(24), default=SentimentLabel.NEUTRAL.value, nullable=False
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class PeerRecognition(Base):
    __tablename__ = "peer_recognitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sender_employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), nullable=False)
    recipient_employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id"), nullable=False, index=True
    )
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
