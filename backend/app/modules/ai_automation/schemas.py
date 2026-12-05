from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, PositiveInt, StringConstraints

from app.modules.core_hr.schemas import (
    ModuleStarterSummaryOut,
    RoadmapTaskItem,
    StarterMetric,
)

__all__ = [
    "CopilotChatIn",
    "CopilotChatOut",
    "CopilotSource",
    "LeaveWorkflowTaskOut",
    "NotificationOut",
    "ModuleStarterSummaryOut",
    "RoadmapTaskItem",
    "StarterMetric",
]


class CopilotChatIn(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class CopilotSource(BaseModel):
    id: int
    slug: str
    title: str
    category: str


class CopilotChatOut(BaseModel):
    answer: str
    sources: list[CopilotSource]


class LeaveWorkflowTaskOut(BaseModel):
    id: int
    employee_name: str
    leave_type: str
    start_date: date
    end_date: date
    days: float
    reason: str | None


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    message: str
    created_at: datetime
    read_at: datetime | None


class OnboardingDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    file_name: str
    category: str


class OnboardingReviewOut(BaseModel):
    id: int
    employee_id: int
    employee_name: str
    status: str
    document_id: int | None
    documents: list[OnboardingDocumentOut]


class OnboardingDocumentLink(BaseModel):
    document_id: PositiveInt


class TrainingSkillGap(BaseModel):
    skill: str
    current_level: int
    required_level: int


class TrainingRecommendationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_title: str
    skill_gaps: list[TrainingSkillGap]
    rationale: str
    status: Literal["PENDING", "ACCEPTED", "REJECTED"]
    reviewed_by_user_id: int | None
    reviewed_at: datetime | None


class TrainingGenerationOut(BaseModel):
    recommendations: list[TrainingRecommendationOut]
    message: str


class TrainingDecisionIn(BaseModel):
    decision: Literal["ACCEPTED", "REJECTED"]
