from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, model_validator


Choice = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class AssessmentQuestion(BaseModel):
    prompt: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    options: list[Choice] = Field(min_length=2, max_length=6)


class DraftQuestion(AssessmentQuestion):
    correct_option: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_choices(self):
        if self.correct_option >= len(self.options):
            raise ValueError("Select a correct option for each question.")
        if len({option.casefold() for option in self.options}) != len(self.options):
            raise ValueError("Question options must be different.")
        return self


class AssessmentDraftInput(BaseModel):
    passing_score: int = Field(ge=1, le=100)
    questions: list[DraftQuestion] = Field(min_length=1, max_length=30)
    version: int | None = Field(default=None, ge=1)
    revision: int | None = Field(default=None, ge=1)


class AssessmentDraft(AssessmentDraftInput):
    revision: int
    version: int


class AssessmentEditor(BaseModel):
    draft: AssessmentDraft | None
    published_version: int | None


class AssessmentPublish(BaseModel):
    version: int = Field(ge=1)
    revision: int = Field(ge=1)


class PublishedAssessment(BaseModel):
    id: int
    version: int
    passing_score: int
    questions: list[AssessmentQuestion]


class AssessmentSubmission(BaseModel):
    assessment_id: int = Field(gt=0)
    submission_id: UUID
    answers: list[int] = Field(min_length=1, max_length=30)


class AssessmentResult(BaseModel):
    id: str
    version: int
    correct_count: int
    question_count: int
    passing_score: int
    passed: bool
    submitted_at: datetime
