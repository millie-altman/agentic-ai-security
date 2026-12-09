"""Collect recently modified CVEs from the NVD 2.0 API."""

import os
import re
from datetime import datetime, timedelta, timezone
from uuid import NAMESPACE_URL, uuid5

from dotenv import dotenv_values
from pydantic import BaseModel, Field, field_validator

from src.collectors.http import HTTPCollector, ResponseValidationError, decode_json
from src.config_loader import ConfigurationError, PROJECT_ROOT, get_source, load_settings, validate_source_url
from src.schemas.intelligence import IntelligenceRecord, IntelligenceType, SeverityLevel, SourceMetadata

PAGE_SIZE = 250
MAX_PAGES = 8


class Description(BaseModel):
    lang: str
    value: str = Field(min_length=1, max_length=20000)


class CVSSData(BaseModel):
    version: str
    baseScore: float = Field(ge=0, le=10, strict=True)
    baseSeverity: str | None = None


class CVSSMetric(BaseModel):
    cvssData: CVSSData
    type: str = ""
    baseSeverity: str | None = None


class Metrics(BaseModel):
    cvssMetricV40: list[CVSSMetric] = Field(default_factory=list)
    cvssMetricV31: list[CVSSMetric] = Field(default_factory=list)
    cvssMetricV30: list[CVSSMetric] = Field(default_factory=list)
    cvssMetricV2: list[CVSSMetric] = Field(default_factory=list)


class CVE(BaseModel):
    id: str = Field(pattern=r"^CVE-[0-9]{4}-[0-9]{4,}$", max_length=32)
    published: datetime
    lastModified: datetime | None = None
    descriptions: list[Description]
    metrics: Metrics = Field(default_factory=Metrics)

    @field_validator("published", "lastModified")
    @classmethod
    def utc_publication_date(cls, value: datetime | None) -> datetime | None:
        return value.replace(tzinfo=value.tzinfo or timezone.utc).astimezone(timezone.utc) if value is not None else None


class Vulnerability(BaseModel):
    cve: CVE


class NVDPage(BaseModel):
    totalResults: int | None = Field(default=None, ge=0)
    vulnerabilities: list[Vulnerability] = Field(max_length=PAGE_SIZE)


class NVDCollector(HTTPCollector):
    def __init__(self):
        super().__init__(get_source("nvd"), load_settings())
        self.truncated = False

    def collect(self, now: datetime) -> list[IntelligenceRecord]:
        # The key may only be sent to NVD, even if the registry is reconfigured.
        validate_source_url(self.url, ["services.nvd.nist.gov"])
        key = os.environ.get("NVD_API_KEY")
        if key is None:
            try:
                key = dotenv_values(PROJECT_ROOT / ".env", interpolate=False).get("NVD_API_KEY")
            except (OSError, UnicodeError):
                raise ConfigurationError("Unable to read the NVD key configuration.") from None
        key = (key or "").strip()
        if key and not re.fullmatch(r"[!-~]{1,256}", key):
            raise ConfigurationError("Invalid NVD key format.")
        self.request_interval = 0.65 if key else 6.1
        headers = {"apiKey": key} if key else {}
        params = {
            "lastModStartDate": (now - timedelta(days=1)).isoformat(timespec="milliseconds"),
            "lastModEndDate": now.isoformat(timespec="milliseconds"),
            "resultsPerPage": PAGE_SIZE,
        }
        records = []
        self.truncated = False
        try:
            for index in range(MAX_PAGES):
                start = index * PAGE_SIZE
                page = NVDPage.model_validate(decode_json(self.fetch({**params, "startIndex": start}, headers)))
                records.extend(self.normalize(row.cve, now) for row in page.vulnerabilities)
                if page.totalResults is None or start + len(page.vulnerabilities) >= page.totalResults:
                    return records
                if len(page.vulnerabilities) != PAGE_SIZE:
                    raise ValueError("Incomplete NVD page.")
        except (ValueError, RecursionError):
            raise ResponseValidationError("Invalid NVD CVE response.") from None
        self.truncated = True
        return records

    def normalize(self, cve: CVE, now: datetime) -> IntelligenceRecord:
        metrics = cve.metrics
        candidates = (
            metrics.cvssMetricV40 or metrics.cvssMetricV31 or metrics.cvssMetricV30 or metrics.cvssMetricV2
        )
        metric = next(
            (item for item in candidates if item.type == "Primary"),
            next(iter(candidates), None),
        )
        severity = SeverityLevel.UNKNOWN
        if metric:
            name = (metric.cvssData.baseSeverity or metric.baseSeverity or "unknown").lower()
            severity = SeverityLevel(name)
        return IntelligenceRecord(
            record_id=uuid5(NAMESPACE_URL, f"threatlens:nvd:{cve.id}"),
            intelligence_type=IntelligenceType.VULNERABILITY,
            cve_id=cve.id,
            title=cve.id,
            description=next(
                (item.value for item in cve.descriptions if item.lang == "en"),
                "English description unavailable.",
            ),
            source=SourceMetadata(
                source_id="nvd",
                source_name=self.source["name"],
                source_url=self.url,
                article_url=f"https://nvd.nist.gov/vuln/detail/{cve.id}",
                trust_level=self.source["trust_level"],
                source_published_at=cve.published,
                source_updated_at=cve.lastModified,
                collected_at=now,
            ),
            severity=severity,
            cvss_score=metric.cvssData.baseScore if metric else None,
            cvss_version=metric.cvssData.version if metric else None,
        )
