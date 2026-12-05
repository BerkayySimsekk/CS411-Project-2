from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, field_validator

DecisionKind = Literal["recruitment", "talent", "workforce"]


class Finding(BaseModel):
    criterion: str
    status: Literal["MET", "GAP", "UNKNOWN"]
    evidence: str


class Subject(BaseModel):
    id: int
    label: str


class DecisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    findings: list[Finding]
    rationale: str
    status: Literal["PENDING", "ACCEPTED", "REJECTED"]
    reviewed_by_user_id: int | None
    reviewed_at: datetime | None


class DecisionEvaluation(BaseModel):
    message: str
    findings: list[Finding]
    recommendation: DecisionOut | None = None


class AllocationInputs(BaseModel):
    department_id: PositiveInt
    skill_id: PositiveInt
    required_level: Annotated[int, Field(ge=1, le=5)]
    hours: Annotated[float, Field(gt=0, le=168)]
    week_start: date
    committed_hours: Annotated[
        dict[PositiveInt, Annotated[float, Field(ge=0, le=168)]], Field(min_length=1)
    ]

    @field_validator("week_start")
    @classmethod
    def validate_week_start(cls, value: date) -> date:
        if value.weekday() != 0:
            raise ValueError("Use a Monday for the allocation week.")
        return value
