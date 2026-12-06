from datetime import date

from pydantic import BaseModel, Field

from app.modules.talent.learning_schemas import LearningSkill


class CourseSkillLevel(BaseModel):
    skill_id: int = Field(gt=0)
    level: int = Field(ge=1, le=5)


class CompletionApprovalInput(BaseModel):
    levels: list[CourseSkillLevel]


class ReviewedSkill(BaseModel):
    skill_id: int
    name: str
    level: int


class CertificateInfo(BaseModel):
    reference: str
    issuer: str
    issued_on: date


class CompletionReview(BaseModel):
    can_approve: bool
    approved_on: date | None
    skills: list[LearningSkill] = Field(default_factory=list)
    levels: list[ReviewedSkill]
    certificate: CertificateInfo | None
