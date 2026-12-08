from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, field_validator

DecisionKind = Literal["recruitment", "talent", "workforce"]


class AllocationMatch(BaseModel):
    employee_code: str
    skill: str
    assessed_level: int
    required_level: int
    roster_size: int
    task_hours: float
    contracted_hours: float
    committed_hours: float
    remaining_hours: float

    def explain(self) -> str:
        return (
            f"{self.employee_code} meets the {self.skill} requirement for the {self.task_hours:g}-hour task "
            f"(assessed {self.assessed_level}/5, required {self.required_level}/5). "
            f"The scenario roster contains {self.roster_size} "
            f"{'person' if self.roster_size == 1 else 'people'}. "
            f"The weekly contract covers {self.contracted_hours:g} hours, with {self.committed_hours:g} hours "
            f"already committed and {self.remaining_hours:g} hours remaining before the task. "
            "No approved leave overlaps the week."
        )


class Finding(BaseModel):
    criterion: str
    status: Literal["MET", "GAP", "UNKNOWN"]
    evidence: str
    allocation_match: AllocationMatch | None = None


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
