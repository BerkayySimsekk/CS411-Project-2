from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, PositiveInt, StringConstraints


class SurveyPublishIn(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=140)]
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=400)]


class SurveyOut(BaseModel):
    id: int
    title: str
    question: str
    has_responded: bool


class SurveyResponseIn(BaseModel):
    rating: Annotated[int, Field(strict=True, ge=1, le=5)]
    comment: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class RatingCount(BaseModel):
    rating: int
    count: int


class SurveyRatingsOut(BaseModel):
    distribution: list[RatingCount]
    response_count: int


Sentiment = Literal["POSITIVE", "NEUTRAL", "NEGATIVE", "MIXED"]
Themes = Annotated[
    list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]],
    Field(max_length=5),
]
SummaryText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=700)]


class CommentAssessment(BaseModel):
    sentiment: Sentiment | None = None
    themes: Themes | None = None
    summary: SummaryText | Annotated[list[SummaryText], Field(max_length=3)] | None = None


class CommentAnalysisOut(BaseModel):
    comment_count: int
    sentiment: Sentiment | None
    themes: Themes
    summary: str


class KudosIn(BaseModel):
    recipient_employee_id: PositiveInt
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class KudosPeerOut(BaseModel):
    id: int
    name: str


class ReceivedKudosOut(BaseModel):
    id: int
    sender_name: str
    message: str
    created_at: datetime


class KudosInboxOut(BaseModel):
    peers: list[KudosPeerOut]
    received: list[ReceivedKudosOut]
