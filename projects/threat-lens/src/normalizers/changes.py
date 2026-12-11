"""Compare source-scoped records while ignoring fetch-only metadata."""

from src.normalizers.deduplicator import IntelligenceDeduplicator


def indexed(records):
    return {(row.source.source_id, row.record_id): row for row in IntelligenceDeduplicator().deduplicate(records)}


def changed_fields(before, after):
    excluded = {"source", "ai_analyzed", "human_reviewed"}
    previous = before.model_dump(exclude=excluded)
    current = after.model_dump(exclude=excluded)
    fields = [field for field in current if current[field] != previous[field]]
    for field in ("source_published_at", "article_url"):
        if getattr(before.source, field) != getattr(after.source, field):
            fields.append(field)
    return fields


def compare_records(before, after):
    old, new = indexed(before), indexed(after)
    changes = []
    for key, row in new.items():
        if key not in old:
            changes.append((row, "added", []))
        elif fields := changed_fields(old[key], row):
            changes.append((row, "updated", fields))
    changes.extend((row, "absent", []) for key, row in old.items() if key not in new)
    return changes
