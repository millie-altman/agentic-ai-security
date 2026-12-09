"""Look up FIRST EPSS scores for CVEs already in the collection."""

import re
from datetime import date

from pydantic import BaseModel, Field

from src.collectors.http import HTTPCollector, ResponseValidationError, decode_json
from src.config_loader import get_source, load_settings
from src.schemas.intelligence import EPSSScore

BATCH_SIZE = 50
MAX_BATCHES = 50


class EPSSRow(BaseModel):
    cve: str
    epss: str = Field(pattern=r"^[01](\.[0-9]+)?$", max_length=20)
    percentile: str = Field(pattern=r"^[01](\.[0-9]+)?$", max_length=20)
    date: date


class EPSSResponse(BaseModel):
    status: str
    data: list[EPSSRow] = Field(max_length=BATCH_SIZE)


class EPSSCollector(HTTPCollector):
    def __init__(self):
        super().__init__(get_source("first_epss"), load_settings())

    def collect(self, cve_ids: set[str]) -> dict[str, EPSSScore]:
        if any(not re.fullmatch(r"CVE-[0-9]{4}-[0-9]{4,}", item) or len(item) > 32 for item in cve_ids):
            raise ResponseValidationError("Invalid CVE identifier for EPSS lookup.")
        scores = {}
        identifiers = sorted(cve_ids)[:BATCH_SIZE * MAX_BATCHES]
        for index in range(0, len(identifiers), BATCH_SIZE):
            batch = identifiers[index:index + BATCH_SIZE]
            scores.update(self.fetch_batch(batch))
        return scores

    def fetch_batch(self, batch: list[str]) -> dict[str, EPSSScore]:
        data = self.fetch({"cve": ",".join(batch), "limit": len(batch)})
        try:
            response = EPSSResponse.model_validate(decode_json(data))
            scores = {}
            if response.status != "OK":
                raise ValueError("Unsuccessful EPSS response.")
            for row in response.data:
                if row.cve not in batch or row.cve in scores:
                    raise ValueError("Unexpected CVE identifier in EPSS response.")
                scores[row.cve] = EPSSScore(
                    probability=float(row.epss),
                    percentile=float(row.percentile),
                    scoring_date=row.date,
                )
            return scores
        except (ValueError, RecursionError):
            raise ResponseValidationError("Invalid FIRST EPSS response.") from None
