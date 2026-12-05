from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


DEFAULT_PERIOD = "2026-H1"
GoalStatus = Literal["OPEN", "DONE", "MISSED"]
GoalAudience = Literal["SELF", "EMPLOYEE", "TEAM", "EVERYONE"]
GoalScope = Literal["PERSONAL", "TEAM", "COMPANY"]
GoalOverdueAction = Literal["extend", "carry_next", "mark_missed"]
FeedbackRelation = Literal["MANAGER", "PEER"]


class GoalCreate(BaseModel):
    employee_id: int | None = None
    audience: GoalAudience = "SELF"
    review_period: str = Field(default=DEFAULT_PERIOD, min_length=6, max_length=24)
    title: str = Field(..., min_length=1, max_length=160)
    target_text: str = Field(..., min_length=1, max_length=2000)
    metric_label: str | None = Field(default=None, max_length=80)
    metric_target: float | None = Field(default=None, gt=0)
    metric_current: float | None = Field(default=None, ge=0)
    due_date: date | None = None
    progress_pct: float = Field(default=0.0, ge=0, le=100)


class GoalUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    target_text: str | None = Field(default=None, min_length=1, max_length=2000)
    metric_label: str | None = Field(default=None, max_length=80)
    metric_target: float | None = Field(default=None, gt=0)
    metric_current: float | None = Field(default=None, ge=0)
    due_date: date | None = None
    progress_pct: float | None = Field(default=None, ge=0, le=100)
    status: GoalStatus | None = None
    overdue_action: GoalOverdueAction | None = None
    extend_days: int | None = Field(default=None, ge=1, le=365)


class GoalOut(BaseModel):
    id: int
    employee_id: int
    employee_name: str
    employee_code: str
    department_name: str
    review_period: str
    title: str
    target_text: str
    metric_label: str | None = None
    metric_target: float | None = None
    metric_current: float | None = None
    due_date: date | None = None
    scope: GoalScope = "PERSONAL"
    shared_group_id: str | None = None
    progress_pct: float
    status: str
    is_overdue: bool = False
    can_edit: bool = False


class GoalPage(BaseModel):
    items: list[GoalOut]
    total: int
    review_period: str


class GoalAssigneeReviewOut(BaseModel):
    id: int
    performance_score: float
    potential_score: float
    okr_completion_pct: float
    summary: str | None = None
    reviewer_name: str | None = None


class GoalAssigneeOut(BaseModel):
    goal_id: int
    employee_id: int
    employee_name: str
    employee_code: str
    department_name: str
    progress_pct: float
    status: str
    metric_label: str | None = None
    metric_target: float | None = None
    metric_current: float | None = None
    review: GoalAssigneeReviewOut | None = None


class GoalContextOut(BaseModel):
    goal: GoalOut
    assignees: list[GoalAssigneeOut]


class ReviewCreate(BaseModel):
    employee_id: int
    review_period: str = Field(default=DEFAULT_PERIOD, min_length=6, max_length=24)
    performance_score: float = Field(..., ge=1, le=5)
    potential_score: float = Field(..., ge=1, le=5)
    summary: str | None = Field(default=None, max_length=4000)


class ReviewUpdate(BaseModel):
    performance_score: float | None = Field(default=None, ge=1, le=5)
    potential_score: float | None = Field(default=None, ge=1, le=5)
    summary: str | None = Field(default=None, max_length=4000)


class ReviewOut(BaseModel):
    id: int
    employee_id: int
    employee_name: str
    employee_code: str
    department_name: str
    review_period: str
    reviewer_id: int | None
    reviewer_name: str | None
    performance_score: float
    potential_score: float
    okr_completion_pct: float
    summary: str | None
    can_edit: bool = False


class ReviewPage(BaseModel):
    items: list[ReviewOut]
    total: int
    review_period: str


class FeedbackCreate(BaseModel):
    subject_employee_id: int
    review_period: str = Field(default=DEFAULT_PERIOD, min_length=6, max_length=24)
    relationship: FeedbackRelation
    score: float = Field(..., ge=1, le=5)
    comment: str | None = Field(default=None, max_length=2000)


class FeedbackOut(BaseModel):
    id: int
    subject_employee_id: int
    subject_name: str
    author_employee_id: int
    author_name: str
    review_period: str
    relationship: str
    score: float
    comment: str | None


class FeedbackPage(BaseModel):
    items: list[FeedbackOut]
    total: int
    review_period: str


class PerformanceEmployeeOut(BaseModel):
    id: int
    full_name: str
    employee_code: str
    department_name: str
    is_self: bool = False
    is_report: bool = False


class PerformanceEmployeePage(BaseModel):
    items: list[PerformanceEmployeeOut]
    total: int
