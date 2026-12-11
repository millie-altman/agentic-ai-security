"""Requests and immutable local article revisions."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

from src.schemas.research import ResearchRequest

ArticleFormat = Literal["technical_brief", "executive_summary", "public_article"]
MAX_ARTICLE_CHARS = 14000


class WriteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    request_id: UUID
    format: ArticleFormat
    instructions: str = Field(default="", max_length=1000)
    research_id: UUID | None = None
    research: ResearchRequest | None = None


class EditRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    request_id: UUID
    draft_id: UUID
    markdown: str = Field(min_length=1, max_length=MAX_ARTICLE_CHARS)
    feedback: str = Field(min_length=1, max_length=1000)


class ManualEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    draft_id: UUID
    markdown: str = Field(min_length=1, max_length=MAX_ARTICLE_CHARS)


class WrittenArticle(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    title: str
    markdown: str
    citations: list[str]


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    draft_id: UUID
    previous_id: UUID | None = None
    research_id: UUID
    created_at: datetime
    format: ArticleFormat
    title: str
    markdown: str = Field(min_length=1, max_length=MAX_ARTICLE_CHARS)
    origin: Literal["generated", "ai_revision", "manual_revision"]
    status: Literal["draft"] = "draft"
    feedback: str = ""


class ReviewDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    draft_id: UUID
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    decision: Literal["approve", "reject"]
    feedback: str = Field(default="", max_length=1000)


class PublicationConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    draft_id: UUID
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    confirmed: Literal[True]
    published_url: HttpUrl | None = None
    published_date: date | None = None

    @field_validator("confirmed", mode="before")
    @classmethod
    def require_confirmation(cls, value):
        if value is not True:
            raise ValueError("Explicit confirmation is required.")
        return value

    @field_validator("published_url")
    @classmethod
    def safe_publication_url(cls, value):
        if value and (value.scheme != "https" or value.username is not None or value.password is not None):
            raise ValueError("Use an HTTPS publication URL without credentials.")
        return value
