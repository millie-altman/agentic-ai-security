"""Retrieve and validate the CISA Known Exploited Vulnerabilities catalog."""

from src.collectors.http import (
    MAX_RETRY_DELAY_SECONDS as MAX_RETRY_DELAY_SECONDS,
    CollectionError as CollectionError,
    HTTPCollector,
    ResponseValidationError as ResponseValidationError,
    decode_json,
)
from src.config_loader import get_source, load_settings
from src.schemas.intelligence import CISACatalog


class CISACollector(HTTPCollector):
    def __init__(self):
        super().__init__(get_source("cisa_kev"), load_settings())

    def collect(self) -> CISACatalog:
        return self._validate_catalog(self.fetch())

    def _validate_catalog(
        self,
        data: bytes,
    ) -> CISACatalog:
        """Validate JSON structure and catalog consistency."""

        try:
            payload = decode_json(data)

            catalog = CISACatalog.model_validate(payload)

        except (
            ValueError,
            RecursionError,
        ) as exc:
            raise ResponseValidationError(
                "Invalid CISA KEV catalog structure."
            ) from exc

        if catalog.count != len(catalog.vulnerabilities):
            raise ResponseValidationError(
                "Catalog vulnerability count mismatch."
            )

        cve_ids = [
            vulnerability.cveID
            for vulnerability in catalog.vulnerabilities
        ]

        if len(cve_ids) != len(set(cve_ids)):
            raise ResponseValidationError(
                "Duplicate CVE identifiers detected."
            )

        return catalog
