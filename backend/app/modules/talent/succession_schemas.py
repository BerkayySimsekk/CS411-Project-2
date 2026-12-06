from typing import Literal

from pydantic import BaseModel, Field


Readiness = Literal["READY_NOW", "DEVELOPING", "LONG_TERM"]


class CriticalPosition(BaseModel):
    id: int
    title: str
    department: str
    has_plan: bool


class SuccessorInput(BaseModel):
    priority: int = Field(ge=1, le=100)
    readiness: Readiness
    notes: str | None = Field(default=None, max_length=1000)


class SuccessorCreate(SuccessorInput):
    employee_id: int = Field(gt=0)


class SuccessorOut(SuccessorCreate):
    employee_name: str
    current_position: str
    eligible: bool


class SuccessionPlanOut(BaseModel):
    position: CriticalPosition
    candidates: list[SuccessorOut]


class SkillMatch(BaseModel):
    employee_id: int
    employee_name: str
    current_position: str
    matched: int
    required: int
    below_required: list[str]
    not_assessed: list[str]


class SkillMatchPage(BaseModel):
    items: list[SkillMatch]
    has_more: bool
