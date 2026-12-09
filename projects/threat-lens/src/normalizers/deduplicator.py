
"""
ThreatLens Intelligence Deduplicator

Removes duplicate intelligence records while preserving
source provenance and the most recently collected data.

Cross-source intelligence correlation is handled separately.
"""

import logging
from uuid import UUID

from src.schemas.intelligence import IntelligenceRecord


logger = logging.getLogger(__name__)


def is_newer(record: IntelligenceRecord, existing: IntelligenceRecord) -> bool:
    current, previous = record.source.source_updated_at, existing.source.source_updated_at
    if current is not None and previous is not None and current != previous:
        return current > previous
    return record.source.collected_at > existing.source.collected_at


class IntelligenceDeduplicator:
    """Remove duplicate standardized intelligence records."""

    def deduplicate(
        self,
        records: list[IntelligenceRecord],
    ) -> list[IntelligenceRecord]:
        """Retain the latest collected record for each identity."""

        unique_records: dict[tuple[str, UUID], IntelligenceRecord] = {}

        for record in records:

            key = (record.source.source_id, record.record_id)
            existing = unique_records.get(key)

            if existing is None:
                unique_records[key] = record
                continue

            if is_newer(record, existing):
                unique_records[key] = record

        result = list(unique_records.values())

        duplicates_removed = len(records) - len(result)

        logger.info(
            "Deduplication complete: %s input records, "
            "%s unique records, %s duplicates removed.",
            len(records),
            len(result),
            duplicates_removed,
        )

        return result
