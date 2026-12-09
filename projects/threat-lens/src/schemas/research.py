"""Local contracts for research requests, evidence, and model assessments."""

import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from src.schemas.intelligence import EPSSScore

MAX_SELECTED = 8
CVE_PATTERN = re.compile(r"\bCVE-[0-9]{4}-[0-9]{4,19}\b", re.IGNORECASE)


class ResearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    topic: str = Field(default="", max_length=500)
    record_ids: list[UUID] = Field(default_factory=list, max_length=MAX_SELECTED)
    cves: list[str] = Field(default_factory=list, max_length=12)
    snapshot: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def require_topic_or_selection(self):
        self.cves = sorted({item.strip().upper() for item in self.cves})
        if any(not CVE_PATTERN.fullmatch(item) for item in self.cves):
            raise ValueError("Invalid CVE identifier.")
        if not self.topic and not self.record_ids and not self.cves:
            raise ValueError("Enter a research topic or select intelligence records.")
        if self.record_ids and not self.snapshot:
            raise ValueError("A snapshot is required when selecting records.")
        return self


class Assessment(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    text: str
    citations: list[str]

    @field_validator("text")
    @classmethod
    def bound_text(cls, value: str) -> str:
        if not 1 <= len(value) <= 1000:
            raise ValueError("Invalid assessment length.")
        return value

    @field_validator("citations")
    @classmethod
    def bound_citations(cls, value: list[str]) -> list[str]:
        if len(value) > 8 or len(value) != len(set(value)):
            raise ValueError("Invalid assessment citations.")
        return value


class Finding(Assessment):
    category: Literal[
        "cve", "affected_systems", "severity", "indicators",
        "impact", "defensive_recommendations", "uncertainties",
    ]


class ModelAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    summary: Assessment
    findings: list[Finding]

    @field_validator("findings")
    @classmethod
    def bound_findings(cls, value: list[Finding]) -> list[Finding]:
        if len(value) > 18:
            raise ValueError("Too many findings.")
        return value


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    citation: str = Field(pattern=r"^S[1-9][0-9]*$")
    source_id: str
    source_name: str
    url: str = Field(pattern=r"^https://[^<>\s\\]+$")
    source_url: str | None = Field(default=None, pattern=r"^https://[^<>\s\\]+$")
    record_id: UUID
    title: str
    excerpt: str
    published_at: AwareDatetime | None = None
    retrieved_at: AwareDatetime | None = None
    cve: str | None = None
    vendor: str | None = None
    product: str | None = None
    severity: str | None = None
    cvss_score: float | None = None
    kev_listed: bool | None = None
    epss: EPSSScore | None = None
    indicators: list[str] = Field(default_factory=list)


class ResearchUsage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    calls: int = Field(default=0, ge=0)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)


class ResearchResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    research_id: UUID
    created_at: datetime
    topic: str
    model: str
    snapshot: str | None
    selected_ids: list[UUID]
    requested_cves: list[str] = Field(default_factory=list)
    evidence: list[Evidence]
    analysis: ModelAnalysis
    usage: ResearchUsage | None = None

    @model_validator(mode="after")
    def validate_citations(self):
        available = {item.citation for item in self.evidence}
        if len(available) != len(self.evidence):
            raise ValueError("Duplicate evidence citations.")
        cve_text = " ".join([self.topic, *self.requested_cves, *(f"{item.cve or ''} {item.title} {item.excerpt}" for item in self.evidence)])
        known_cves = {match.upper() for match in CVE_PATTERN.findall(cve_text)}
        for statement in (self.analysis.summary, *self.analysis.findings):
            if not set(statement.citations) <= available:
                raise ValueError("Analysis contains a citation outside the evidence set.")
            if not {match.upper() for match in CVE_PATTERN.findall(statement.text)} <= known_cves:
                raise ValueError("Analysis contains an unsupported CVE identifier.")
        return self
