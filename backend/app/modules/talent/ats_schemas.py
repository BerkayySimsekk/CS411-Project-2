from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


RequisitionStatusLiteral = Literal["OPEN", "ON_HOLD", "CLOSED"]
CandidateStageLiteral = Literal[
    "APPLIED", "SCREENING", "INTERVIEW", "OFFER", "HIRED", "REJECTED"
]
WorkArrangementLiteral = Literal["ONSITE", "HYBRID", "REMOTE"]


class RequisitionCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=140)
    department_id: int
    position_id: int
    openings: int = Field(..., ge=1, le=50)


class RequisitionStatusUpdate(BaseModel):
    status: RequisitionStatusLiteral


class SkillRequirement(BaseModel):
    name: str
    required_level: int


class RequisitionOut(BaseModel):
    id: int
    req_code: str
    title: str
    department_id: int
    department_name: str
    position_id: int
    position_title: str
    position_level: str
    position_description: str | None
    salary_min: float
    salary_max: float
    skills: list[SkillRequirement]
    status: str
    openings: int
    hired_count: int
    active_candidate_count: int
    opened_date: date
    closed_date: date | None


class RequisitionPage(BaseModel):
    items: list[RequisitionOut]
    total: int
    limit: int
    offset: int


class CandidateCreate(BaseModel):
    requisition_id: int
    full_name: str = Field(..., min_length=1, max_length=140)
    email: str = Field(..., min_length=5, max_length=255)
    resume_summary: str | None = None
    applied_date: date | None = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or cleaned.startswith("@") or cleaned.endswith("@"):
            raise ValueError("Enter a valid email address.")
        return cleaned


class CandidateUpdate(BaseModel):
    stage: CandidateStageLiteral | None = None
    resume_summary: str | None = None


class SkillTickUpdate(BaseModel):
    skill_names: list[str] = Field(default_factory=list)


class ScorecardCreate(BaseModel):
    interviewer_employee_id: int
    score: int = Field(..., ge=1, le=5)
    notes: str | None = Field(default=None, max_length=2000)


class ScorecardOut(BaseModel):
    id: int
    candidate_id: int
    interviewer_employee_id: int
    interviewer_name: str
    score: int
    notes: str | None
    created_at: datetime


class CandidateOut(BaseModel):
    id: int
    requisition_id: int
    full_name: str
    email: str
    phone: str | None
    stage: str
    match_score: float
    matched_skills: list[str]
    position_skill_names: list[str]
    resume_summary: str | None
    score_source: Literal["FILE", "MANUAL"] | None
    cv_filename: str | None
    applied_date: date
    hired_date: date | None
    hired_employee_id: int | None
    hired_employee_code: str | None
    allowed_next_stages: list[str]
    scorecards: list[ScorecardOut]


class CandidatePage(BaseModel):
    items: list[CandidateOut]
    total: int
    limit: int
    offset: int


class HireRequest(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=80)
    last_name: str = Field(..., min_length=1, max_length=80)
    base_salary: float = Field(..., gt=0)
    work_arrangement: WorkArrangementLiteral = "HYBRID"
    manager_id: int | None = None
    hire_date: date | None = None
    phone: str | None = Field(default=None, max_length=40)


class HireManagerOut(BaseModel):
    id: int
    full_name: str
    position_title: str


class HireManagerPage(BaseModel):
    items: list[HireManagerOut]
    total: int


class HireResult(BaseModel):
    candidate: CandidateOut
    employee_id: int
    employee_code: str
    already_hired: bool = False
