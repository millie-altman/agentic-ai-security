"""Collect and independently verify local threat intelligence snapshots."""

import logging
import time
from datetime import datetime, timezone
from uuid import NAMESPACE_URL, uuid5

from src.collectors.cisa_collector import CISACollector
from src.collectors.epss_collector import EPSSCollector
from src.collectors.http import CollectionError
from src.collectors.nvd_collector import NVDCollector
from src.collectors.rss_collector import RSSCollector
from src.config_loader import ConfigurationError, load_sources
from src.normalizers.changes import compare_records
from src.normalizers.deduplicator import IntelligenceDeduplicator, is_newer
from src.normalizers.normalizer import IntelligenceNormalizer
from src.schemas.intelligence import CISACatalog, CollectionChanges, CollectionMetadata, IntelligenceRecord
from src.storage import JSONStorage

logger = logging.getLogger("threatlens")


class PipelineError(Exception):
    """Raised when pipeline verification fails."""


def verify_normalized_records(
    catalog: CISACatalog,
    records: list[IntelligenceRecord],
    collected_at: datetime,
) -> None:
    """Verify normalized intelligence against its source."""

    if len(records) != catalog.count:
        raise PipelineError(
            "Normalization record count mismatch."
        )

    expected = {
        vulnerability.cveID: vulnerability
        for vulnerability in catalog.vulnerabilities
    }

    if len(expected) != catalog.count:
        raise PipelineError(
            "Source catalog contains inconsistent identifiers."
        )

    observed = set()

    for record in records:

        if record.cve_id not in expected:
            raise PipelineError(
                "Unexpected normalized CVE identifier."
            )

        if record.cve_id in observed:
            raise PipelineError(
                "Duplicate normalized CVE identifier."
            )

        observed.add(record.cve_id)

        vulnerability = expected[record.cve_id]

        expected_id = uuid5(
            NAMESPACE_URL,
            f"threatlens:cisa_kev:{record.cve_id}",
        )

        if record.record_id != expected_id:
            raise PipelineError(
                "Normalized record identity mismatch."
            )

        if (
            record.source.source_id != "cisa_kev"
            or record.source.source_version
            != catalog.catalogVersion
            or record.source.source_published_at
            != catalog.dateReleased
            or record.source.collected_at != collected_at
        ):
            raise PipelineError(
                "Normalized source provenance mismatch."
            )

        expected_fields = {
            "title": vulnerability.vulnerabilityName,
            "description": vulnerability.shortDescription,
            "vendor": vulnerability.vendorProject,
            "product": vulnerability.product,
            "date_added": vulnerability.dateAdded,
            "remediation_due_date": vulnerability.dueDate,
            "remediation": vulnerability.requiredAction,
            "notes": vulnerability.notes,
            "cwes": vulnerability.cwes,
            "ransomware_association": (
                vulnerability.knownRansomwareCampaignUse
            ),
            "known_exploited": True,
            "ai_analyzed": False,
            "human_reviewed": False,
        }

        for field, expected_value in expected_fields.items():

            if getattr(record, field) != expected_value:
                raise PipelineError(
                    "Normalized intelligence field mismatch."
                )


def verify_deduplicated_records(
    original_records: list[IntelligenceRecord],
    unique_records: list[IntelligenceRecord],
) -> None:
    """Verify deduplication preserved expected intelligence."""

    expected = {}

    for record in original_records:

        key = (record.source.source_id, record.record_id)
        existing = expected.get(key)

        if existing is None or is_newer(record, existing):
            expected[key] = record

    actual = {
        (record.source.source_id, record.record_id): record
        for record in unique_records
    }

    if len(actual) != len(unique_records):
        raise PipelineError(
            "Duplicate identifiers remain after processing."
        )

    if actual.keys() != expected.keys():
        raise PipelineError(
            "Deduplication record identity mismatch."
        )

    if actual != expected:
        raise PipelineError(
            "Deduplication record content mismatch."
        )


def collect_optional(source_id: str, collect, failures: set[str]):
    try:
        return collect()
    except (CollectionError, ConfigurationError):
        logger.warning("Intelligence source unavailable: %s", source_id)
        failures.add(source_id)
        return None


def extend_collection(
    records: list[IntelligenceRecord],
    catalog: CISACatalog | None,
    collected_at: datetime,
    failures: set[str],
    partial: set[str],
) -> set[str]:
    sources = {
        source_id: source
        for source_id, source in load_sources().items()
        if isinstance(source, dict) and source.get("enabled") is True
    }
    if "nvd" in sources:
        def collect_nvd():
            collector = NVDCollector()
            found = collector.collect(collected_at)
            if collector.truncated:
                partial.add("nvd")
            return found

        records.extend(collect_optional("nvd", collect_nvd, failures) or [])
    for source_id, source in sources.items():
        if source.get("type") == "rss":
            records.extend(
                collect_optional(source_id, lambda: RSSCollector(source_id).collect(collected_at), failures) or []
            )

    cve_ids = {record.cve_id for record in records if record.cve_id}
    scores = {}
    if cve_ids and "first_epss" in sources:
        scores = collect_optional("first_epss", lambda: EPSSCollector().collect(cve_ids), failures) or {}
    kev_ids = {row.cveID for row in catalog.vulnerabilities} if catalog is not None else None
    for record in records:
        if record.cve_id:
            record.epss = scores.get(record.cve_id)
            if kev_ids is not None:
                record.kev_listed = record.cve_id in kev_ids
    return {"nvd", "first_epss"}.intersection(sources) | {
        source_id for source_id, source in sources.items() if source.get("type") == "rss"
    }


def run_full_pipeline(storage: JSONStorage | None = None) -> dict:
    return run_pipeline(include_additional=True, storage=storage)


def run_pipeline(*, include_additional: bool = False, storage: JSONStorage | None = None) -> dict:
    """Execute the complete intelligence pipeline."""

    start_time = time.perf_counter()

    logger.info("Initializing intelligence pipeline.")

    normalizer = IntelligenceNormalizer()
    deduplicator = IntelligenceDeduplicator()
    storage = storage or JSONStorage()
    baseline, previous = storage.latest_intelligence(require_valid=False) if include_additional else (None, [])

    # Collect source intelligence.

    logger.info("Collecting CISA KEV intelligence.")

    failures: set[str] = set()
    partial: set[str] = set()
    catalog = (
        collect_optional("cisa_kev", lambda: CISACollector().collect(), failures)
        if include_additional else CISACollector().collect()
    )

    collected_at = datetime.now(timezone.utc)

    # Normalize source intelligence.

    logger.info("Normalizing intelligence records.")

    records = []
    if catalog is not None:
        records = normalizer.normalize_cisa_catalog(catalog, collected_at=collected_at)
        verify_normalized_records(catalog, records, collected_at)
    attempted = {"cisa_kev"}
    statuses = {}
    if include_additional:
        attempted.update(extend_collection(records, catalog, collected_at, failures, partial))
        if "first_epss" in attempted and not any(record.cve_id for record in records):
            attempted.remove("first_epss")
            statuses["first_epss"] = "skipped"
    if catalog is None and not records and not (attempted - failures):
        raise CollectionError("No source returned intelligence.")

    # Preserve a separate verification baseline.

    original_records = [
        record.model_copy(deep=True)
        for record in records
    ]

    # Remove duplicate intelligence records.

    logger.info("Deduplicating intelligence records.")

    unique_records = deduplicator.deduplicate(
        records
    )

    verify_deduplicated_records(
        original_records,
        unique_records,
    )

    duplicates_removed = (
        len(original_records) - len(unique_records)
    )
    # Preserve observations that aged out of recent feeds or whose sources failed.
    if previous:
        previous_scores = {row.cve_id: row.epss for row in previous if row.epss is not None}
        for row in unique_records:
            if row.epss is None:
                row.epss = previous_scores.get(row.cve_id)
        candidate_records = [*previous, *unique_records]
        unique_records = deduplicator.deduplicate(candidate_records)
        verify_deduplicated_records(candidate_records, unique_records)
        if catalog is not None:
            kev_ids = {row.cveID for row in catalog.vulnerabilities}
            unique_records = [
                row.model_copy(update={"kev_listed": row.cve_id in kev_ids}) if row.cve_id else row
                for row in unique_records
            ]
    changes = compare_records(previous, unique_records)
    change_counts = CollectionChanges(
        baseline=baseline, added=sum(kind == "added" for _, kind, _ in changes),
        updated=sum(kind == "updated" for _, kind, _ in changes),
    )

    # Persist source and processed intelligence.

    logger.info("Persisting intelligence snapshots.")

    raw_path = storage.save_cisa_catalog(catalog) if catalog is not None else None

    status = "PARTIAL" if failures or partial else "SUCCESS"
    statuses.update({source: "unavailable" if source in failures else "collected" for source in sorted(attempted)})
    statuses.update(dict.fromkeys(partial, "partial"))
    processed_path = storage.save_intelligence(unique_records, CollectionMetadata(
        collected_at=collected_at, status=status, sources=statuses,
        raw_snapshot=raw_path.name if raw_path is not None else None,
        changes=change_counts,
    ))

    # Reload and verify persisted intelligence.

    logger.info("Verifying stored intelligence.")

    loaded_catalog = storage.load_cisa_catalog(raw_path) if raw_path is not None else None

    loaded_records = storage.load_intelligence(
        processed_path
    )

    if loaded_catalog != catalog:
        raise PipelineError(
            "Raw catalog round-trip verification failed."
        )

    if loaded_records != unique_records:
        raise PipelineError(
            "Processed intelligence verification failed."
        )

    duration = time.perf_counter() - start_time

    logger.info(
        "Intelligence pipeline completed successfully."
    )

    return {
        "source": "Configured intelligence sources" if include_additional else "CISA KEV",
        "catalog_version": catalog.catalogVersion if catalog is not None else "Unavailable",
        "collected_at": collected_at.isoformat(),
        "records_collected": len(original_records),
        "records_normalized": len(original_records),
        "unique_records": len(unique_records),
        "duplicates_removed": duplicates_removed,
        "records_reloaded": len(loaded_records),
        "raw_snapshot": raw_path.name if raw_path is not None else "Unavailable",
        "processed_snapshot": processed_path.name,
        "integrity_verified": True,
        "duration_seconds": round(duration, 2),
        "status": status,
        "sources": statuses,
        "changes": change_counts.model_dump(),
    }
