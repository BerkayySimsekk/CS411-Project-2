from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.modules.talent.learning_schemas import CourseDetailsUpdate, LearningCourse


CourseStatus = Literal["DRAFT", "PENDING_REVIEW", "RETURNED", "PUBLISHED"]


class CourseAuthoringInput(CourseDetailsUpdate):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*$")]
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    skill_ids: list[Annotated[int, Field(gt=0)]] = Field(min_length=1, max_length=100)


class CourseAuthoringUpdate(CourseAuthoringInput):
    revision: int = Field(ge=1)


class CourseDecision(BaseModel):
    action: Literal["SUBMIT", "PUBLISH", "RETURN"]
    revision: int = Field(ge=1)
    note: str | None = Field(default=None, max_length=1000)


class AuthoredCourse(LearningCourse):
    status: CourseStatus
    revision: int
    review_note: str | None = None
