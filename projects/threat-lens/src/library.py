"""Read and back up verified local intelligence and research."""

import base64
import binascii
import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.config_loader import SecurityValidationError, load_sources, validate_source_url
from src.schemas.research import CVE_PATTERN
from src.storage import JSONStorage, SNAPSHOT_NAMES, StorageError

Category = Literal["processed", "research", "raw"]
MAX_BACKUP_BYTES = 80 * 1024 * 1024
MAX_BACKUP_ENTRIES = 2000


class BackupEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: Category
    name: str = Field(max_length=100)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    content: str = Field(max_length=MAX_BACKUP_BYTES)


class Backup(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: Literal[1]
    entries: list[BackupEntry] = Field(max_length=MAX_BACKUP_ENTRIES)


class BackupConflict(Exception):
    """The backup conflicts with local files or fails verification."""


def load_entry(storage, category, name, path):
    if category == "processed":
        return storage.load_collection(path)
    if category == "research":
        return storage.load_research(UUID(Path(name).stem))
    return storage.load_cisa_catalog(path)


def read_entry(storage, category, name):
    path = storage.library_path(category, name)
    return load_entry(storage, category, name, path)


def snapshot_date(name):
    try:
        stamp = name.split("_", 2)[1]
        return datetime.strptime(stamp, "%Y%m%dT%H%M%S%fZ").replace(tzinfo=timezone.utc)
    except (IndexError, ValueError):
        return None


def describe_entry(storage, category, name):
    row = {"category": category, "id": name, "created_at": snapshot_date(name), "integrity": "failed"}
    try:
        item = read_entry(storage, category, name)
    except (StorageError, RuntimeError):
        return row, ""
    if category == "processed":
        metadata = item.metadata
        sources = {record.source.source_id for record in item.records}
        if metadata:
            sources.update(metadata.sources)
        cves = {record.cve_id for record in item.records if record.cve_id}
        searchable = " ".join(f"{record.title} {record.description}" for record in item.records)
        row.update(count=len(item.records), sources=sorted(sources), cves=sorted(cves),
                   collection_status=metadata.status if metadata else None,
                   created_at=metadata.collected_at if metadata else row["created_at"])
    elif category == "raw":
        row.update(count=item.count, sources=["cisa_kev"], cves=[record.cveID for record in item.vulnerabilities])
        searchable = item.title
    else:
        sources = {entry.source_id for entry in item.evidence}
        searchable = " ".join([item.topic, *item.requested_cves, item.analysis.summary.text,
                               *(finding.text for finding in item.analysis.findings),
                               *(f"{entry.cve or ''} {entry.title}" for entry in item.evidence)])
        cves = {match.upper() for match in CVE_PATTERN.findall(searchable)}
        row.update(count=len(item.analysis.findings), sources=sorted(sources), cves=sorted(cves),
                   topic=item.topic, snapshot=item.snapshot, created_at=item.created_at)
    row["integrity"] = "verified"
    return row, searchable


def list_entries(storage, q, source, day, offset, limit, category=None):
    rows = []
    query = q.strip().casefold()
    categories = (category,) if category else ("processed", "research")
    for kind in categories:
        for name in storage.library_names(kind):
            row, searchable = describe_entry(storage, kind, name)
            if query and query not in searchable.casefold() and not any(
                query in cve.casefold() for cve in row.get("cves", [])
            ):
                continue
            if source and source not in row.get("sources", []):
                continue
            if day and (row["created_at"] is None or row["created_at"].astimezone(timezone.utc).date() != day):
                continue
            rows.append(row)
    rows.sort(key=lambda row: row["created_at"].timestamp() if row["created_at"] else float("-inf"), reverse=True)
    page = rows[offset:offset + limit]
    for row in page:
        row.pop("cves", None)
    return {"entries": page, "total": len(rows)}


def original_content(storage, category, name):
    read_entry(storage, category, name)
    return storage.verified_bytes(storage.library_path(category, name))


def export_backup(storage, selected=None):
    entries = []
    used = 0
    selection = [selected] if selected else (
        (category, name) for category in SNAPSHOT_NAMES for name in storage.library_names(category)
    )
    for category, name in selection:
        content = original_content(storage, category, name)
        used += 4 * ((len(content) + 2) // 3) + 256
        if used >= MAX_BACKUP_BYTES or len(entries) >= MAX_BACKUP_ENTRIES:
            raise BackupConflict("The library exceeds the local backup size limit.")
        entries.append(BackupEntry(category=category, name=name, sha256=hashlib.sha256(content).hexdigest(),
                                   content=base64.b64encode(content).decode("ascii")))
    return Backup(version=1, entries=entries)


def validate_restored_link(source, cve, url, sources):
    if source == "nvd" and cve and url == f"https://nvd.nist.gov/vuln/detail/{cve}":
        return
    config = sources.get(source, {})
    validate_source_url(url, config.get("allowed_hosts", []) if isinstance(config, dict) else [])


def restore_backup(storage, backup):
    pending = {}
    seen = set()
    sources = load_sources() if any(entry.category != "raw" for entry in backup.entries) else {}
    with TemporaryDirectory(dir=storage.data_directory) as directory:
        staged = JSONStorage(Path(directory))
        for entry in backup.entries:
            try:
                target = storage.library_path(entry.category, entry.name)
                if target in seen:
                    raise BackupConflict("The backup contains duplicate snapshot IDs.")
                seen.add(target)
                content = base64.b64decode(entry.content, validate=True)
                if hashlib.sha256(content).hexdigest() != entry.sha256:
                    raise BackupConflict("A backup checksum did not match.")
                path = staged.library_path(entry.category, entry.name)
                path.parent.mkdir(exist_ok=True)
                staged._atomic_write(path, content)
                staged._atomic_write(path.with_suffix(".sha256"), entry.sha256.encode("ascii"))
                restored = read_entry(staged, entry.category, entry.name)
                if entry.category == "research":
                    for evidence in restored.evidence:
                        validate_restored_link(evidence.source_id, evidence.cve, evidence.url, sources)
                elif entry.category == "processed":
                    for record in restored.records:
                        source = record.source
                        validate_restored_link(source.source_id, record.cve_id, str(source.source_url), sources)
                        if source.article_url:
                            validate_restored_link(source.source_id, record.cve_id, str(source.article_url), sources)
                sidecar = target.with_suffix(".sha256")
                if any(item.exists() or item.is_symlink() for item in (target, sidecar)):
                    if storage.verified_bytes(target) != content:
                        raise BackupConflict("A snapshot ID already has different local content.")
                else:
                    pending[target] = path
            except (StorageError, SecurityValidationError, binascii.Error, ValueError) as exc:
                raise BackupConflict("A backup entry failed validation or conflicts with local storage.") from exc
        for target, path in pending.items():
            target.parent.mkdir(exist_ok=True)
            sidecar = target.with_suffix(".sha256")
            try:
                os.link(path.with_suffix(".sha256"), sidecar)
                try:
                    os.link(path, target)
                except OSError:
                    sidecar.unlink()
                    raise
            except OSError as exc:
                raise BackupConflict("Restore could not complete. Existing files were preserved.") from exc
    return {"restored": len(pending), "already_present": len(seen) - len(pending)}
