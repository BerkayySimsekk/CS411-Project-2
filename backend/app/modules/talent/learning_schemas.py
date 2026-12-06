from datetime import date

from pydantic import BaseModel, Field, HttpUrl


class LearningSkill(BaseModel):
    id: int
    name: str


class LearningCourse(BaseModel):
    id: int
    code: str
    title: str
    skills: list[LearningSkill]
    department_id: int | None = None
    department_name: str | None = None
    can_edit_assessment: bool = False
    description: str | None = None
    external_url: str | None = None
    certificate_issuer: str | None = None


class SkillRequirementProgress(BaseModel):
    skill: LearningSkill
    required_level: int
    assessed_level: int | None
    last_assessed_date: date | None
    gap: int | None
    course_ids: list[int]


class EmployeeLearningProfile(BaseModel):
    position_title: str | None
    requirements: list[SkillRequirementProgress]

class CourseDetailsUpdate(BaseModel):
    department_id: int | None = Field(default=None, gt=0)
    description: str | None = Field(default=None, max_length=4000)
    external_url: HttpUrl | None = None
    certificate_issuer: str | None = Field(default=None, max_length=160)


class EnrollmentCreate(BaseModel):
    course_id: int = Field(gt=0)


class LearningEnrollment(BaseModel):
    id: int
    course_id: int
    course_title: str
    enrolled_on: date
    status: str
