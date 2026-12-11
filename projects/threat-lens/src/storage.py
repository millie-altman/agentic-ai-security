
"""
ThreatLens JSON Storage

Persists validated intelligence snapshots using atomic
file replacement and SHA-256 integrity checksums.

Includes bounded file reads, strict JSON parsing,
checksum validation, and storage failure recovery.
"""

import hashlib
import json
import logging
import os
import re
import tempfile

from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from pydantic import ValidationError

from src.citations import validate_source_reference
from src.config_loader import PROJECT_ROOT, SecurityValidationError, load_sources
from src.schemas.research import ResearchResult
from src.schemas.writing import Draft

from src.schemas.intelligence import (
    CISACatalog,
    CollectionMetadata,
    CollectionSnapshot,
    IntelligenceRecord,
)


logger = logging.getLogger(__name__)


# Storage security limits

MAX_SNAPSHOT_SIZE_BYTES = 50 * 1024 * 1024
MAX_CHECKSUM_SIZE_BYTES = 128
SHA256_HEX_LENGTH = 64
SNAPSHOT_NAME = re.compile(r"intelligence_[0-9]{8}T[0-9]{12}Z_[a-f0-9]{32}\.json")
RAW_SNAPSHOT_NAME = re.compile(r"cisa_kev_[0-9]{8}T[0-9]{12}Z_[a-f0-9]{32}\.json")
RESEARCH_NAME = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\.json")
SNAPSHOT_NAMES = {"processed": SNAPSHOT_NAME, "raw": RAW_SNAPSHOT_NAME, "research": RESEARCH_NAME}


class StorageError(Exception):
    """Raised when intelligence storage operations fail."""


def reject_duplicate_keys(pairs: list[tuple]) -> dict:
    """Reject ambiguous JSON objects containing duplicate keys."""

    result = {}

    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key detected.")

        result[key] = value

    return result


def reject_invalid_constant(value: str):
    """Reject nonstandard JSON numeric constants."""

    raise ValueError("Invalid JSON numeric constant.")


class JSONStorage:
    """Manage local intelligence snapshots."""

    def __init__(self, data_directory: Path | None = None):

        self.data_directory = (
            Path(data_directory)
            if data_directory is not None
            else PROJECT_ROOT / "data"
        ).resolve()

        self.raw_directory = self.data_directory / "raw"

        self.processed_directory = (
            self.data_directory / "processed"
        )

        try:
            self.raw_directory.mkdir(
                parents=True,
                exist_ok=True,
            )

            self.processed_directory.mkdir(
                parents=True,
                exist_ok=True,
            )

        except OSError as exc:
            raise StorageError(
                "Unable to initialize storage directories."
            ) from exc

    def _validate_path(self, path: Path) -> Path:
        """Prevent storage operations outside the data directory."""

        resolved = path.resolve()

        if not resolved.is_relative_to(self.data_directory):
            raise StorageError(
                "Storage path is outside the approved directory."
            )

        return resolved

    def _generate_filename(self, prefix: str) -> str:
        """Generate a unique timestamped snapshot filename."""

        timestamp = datetime.now(timezone.utc).strftime(
            "%Y%m%dT%H%M%S%fZ"
        )

        return (
            f"{prefix}_{timestamp}_{uuid4().hex}.json"
        )

    def _read_bounded(
        self,
        path: Path,
        maximum_size: int,
    ) -> bytes:
        """Read a file without exceeding the permitted size."""

        path = self._validate_path(path)

        try:
            with path.open("rb") as file:
                content = file.read(maximum_size + 1)

        except OSError as exc:
            raise StorageError(
                "Unable to read intelligence snapshot."
            ) from exc

        if len(content) > maximum_size:
            raise StorageError(
                "Storage file exceeds maximum allowed size."
            )

        return content

    def _atomic_write(
        self,
        path: Path,
        content: bytes,
    ) -> None:
        """Publish complete bytes without overwriting an existing file."""

        path = self._validate_path(path)

        temporary_path = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=path.parent,
                delete=False,
            ) as temporary_file:

                temporary_path = Path(
                    temporary_file.name
                )

                temporary_file.write(content)
                temporary_file.flush()

                os.fsync(temporary_file.fileno())

            os.link(temporary_path, path)

        except OSError as exc:
            raise StorageError(
                "Unable to write intelligence snapshot."
            ) from exc

        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)

                except OSError:
                    logger.warning(
                        "Unable to remove temporary storage file."
                    )

    def _save_json(
        self,
        path: Path,
        payload: dict | list,
    ) -> Path:
        """Serialize and save intelligence with a checksum."""

        path = self._validate_path(path)

        try:
            content = json.dumps(
                payload,
                indent=2,
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")

        except (ValueError, TypeError, RecursionError) as exc:
            raise StorageError(
                "Unable to serialize intelligence."
            ) from exc

        if len(content) > MAX_SNAPSHOT_SIZE_BYTES:
            raise StorageError(
                "Snapshot exceeds maximum allowed size."
            )

        checksum = hashlib.sha256(content).hexdigest()

        checksum_path = self._validate_path(
            path.with_suffix(".sha256")
        )

        if path.exists() or checksum_path.exists():
            raise StorageError(
                "Snapshot destination already exists."
            )

        self._atomic_write(path, content)

        try:
            self._atomic_write(
                checksum_path,
                checksum.encode("ascii"),
            )

        except StorageError:
            try:
                path.unlink(missing_ok=True)

            except OSError:
                logger.warning(
                    "Unable to remove incomplete snapshot."
                )

            raise

        logger.info(
            "Intelligence snapshot saved: %s",
            path.name,
        )

        return path

    def _load_json(self, path: Path) -> dict | list:
        """Load and verify stored intelligence securely."""

        content = self.verified_bytes(Path(path))
        try:
            payload = json.loads(
                content,
                object_pairs_hook=reject_duplicate_keys,
                parse_constant=reject_invalid_constant,
            )
        except (ValueError, RecursionError) as exc:
            raise StorageError("Invalid stored intelligence JSON.") from exc
        if not isinstance(payload, (dict, list)):
            raise StorageError("Invalid intelligence JSON structure.")
        return payload

    def verified_bytes(self, path: Path) -> bytes:
        """Read the original bytes with the shared checksum and size checks."""
        path = path.absolute()
        if self._validate_path(path) != path or path.is_symlink() or path.with_suffix(".sha256").is_symlink():
            raise StorageError("Unexpected snapshot path.")

        checksum_path = self._validate_path(
            path.with_suffix(".sha256")
        )

        content = self._read_bounded(
            path,
            MAX_SNAPSHOT_SIZE_BYTES,
        )

        checksum_content = self._read_bounded(
            checksum_path,
            MAX_CHECKSUM_SIZE_BYTES,
        )

        try:
            expected_checksum = (
                checksum_content.decode("ascii").strip()
            )

        except UnicodeError as exc:
            raise StorageError(
                "Invalid checksum encoding."
            ) from exc

        if not re.fullmatch(
            rf"[0-9a-f]{{{SHA256_HEX_LENGTH}}}",
            expected_checksum,
        ):
            raise StorageError(
                "Invalid checksum format."
            )

        actual_checksum = hashlib.sha256(
            content
        ).hexdigest()

        if actual_checksum != expected_checksum:
            raise StorageError(
                "Intelligence snapshot integrity check failed."
            )

        return content

    def save_cisa_catalog(
        self,
        catalog: CISACatalog,
    ) -> Path:
        """Save a validated CISA source snapshot."""

        path = self.raw_directory / (
            self._generate_filename("cisa_kev")
        )

        return self._save_json(
            path,
            catalog.model_dump(mode="json"),
        )

    def save_intelligence(
        self,
        records: list[IntelligenceRecord],
        metadata: CollectionMetadata | None = None,
    ) -> Path:
        """Save standardized intelligence records."""

        path = self.processed_directory / (
            self._generate_filename("intelligence")
        )

        rows = [
            record.model_dump(mode="json")
            for record in records
        ]

        payload = {"metadata": metadata.model_dump(mode="json"), "records": rows} if metadata else rows
        return self._save_json(path, payload)

    def load_cisa_catalog(
        self,
        path: Path,
    ) -> CISACatalog:
        """Reload and validate a saved CISA catalog."""

        payload = self._load_json(path)

        try:
            catalog = CISACatalog.model_validate(payload)

        except ValidationError as exc:
            raise StorageError(
                "Stored CISA catalog failed validation."
            ) from exc

        if catalog.count != len(catalog.vulnerabilities):
            raise StorageError(
                "Stored catalog count mismatch."
            )

        return catalog

    def load_intelligence(
        self,
        path: Path,
    ) -> list[IntelligenceRecord]:
        """Reload and validate standardized intelligence."""

        return self.load_collection(path).records

    def load_collection(self, path: Path) -> CollectionSnapshot:
        payload = self._load_json(path)
        try:
            return CollectionSnapshot.model_validate({"records": payload} if isinstance(payload, list) else payload)

        except ValidationError as exc:
            raise StorageError(
                "Stored intelligence failed validation."
            ) from exc

    def library_path(self, category: str, name: str) -> Path:
        directory = self.data_directory / category
        if not SNAPSHOT_NAMES[category].fullmatch(name) or directory.resolve() != directory:
            raise StorageError("Unexpected library path.")
        return directory / name

    def library_names(self, category: str) -> list[str]:
        directory = self.data_directory / category
        if directory.resolve() != directory:
            raise StorageError("Unexpected library directory.")
        names = {path.name for path in directory.glob("*.json")}
        names.update(path.with_suffix(".json").name for path in directory.glob("*.sha256"))
        return sorted((name for name in names if SNAPSHOT_NAMES[category].fullmatch(name)), reverse=True)

    def latest_intelligence(self, *, require_valid: bool = True) -> tuple[str | None, list[IntelligenceRecord]]:
        """Load the newest verified snapshot, leaving rejected files in place."""
        directory = self.processed_directory
        if directory.resolve() != directory:
            raise StorageError("Unexpected snapshot directory.")
        candidates = sorted(
            (path for path in directory.iterdir() if SNAPSHOT_NAME.fullmatch(path.name)),
            reverse=True,
        )
        for path in candidates:
            try:
                return path.name, self.load_intelligence(path)
            except (OSError, RuntimeError, StorageError):
                logger.warning("Unable to verify intelligence snapshot: %s", path.name)
        if candidates and require_valid:
            raise StorageError("No intelligence snapshot could be verified.")
        return None, []

    def save_research(self, result: ResearchResult) -> Path:
        directory = self.data_directory / "research"
        if directory.resolve() != directory:
            raise StorageError("Unexpected research directory.")
        try:
            directory.mkdir(exist_ok=True)
        except OSError as exc:
            raise StorageError("Unable to initialize research storage.") from exc
        path = directory / f"{result.research_id}.json"
        return self._save_json(path, result.model_dump(mode="json"))

    def load_research(self, research_id: UUID) -> ResearchResult:
        path = self.library_path("research", f"{research_id}.json")
        payload = self._load_json(path)
        try:
            result = ResearchResult.model_validate(payload)
            sources = load_sources() if result.evidence else {}
            for item in result.evidence:
                validate_source_reference(item.source_id, item.cve, item.url, sources)
                if item.source_url is not None:
                    validate_source_reference(item.source_id, item.cve, item.source_url, sources)
        except (SecurityValidationError, ValidationError) as exc:
            raise StorageError("Stored research failed validation.") from exc
        if result.research_id != research_id:
            raise StorageError("Stored research identifier does not match.")
        return result

    def recent_ids(self, category: str, limit: int | None = 50) -> list[UUID]:
        directory = self.data_directory / ("research" if category == "research" else "articles/drafts")
        if directory.resolve() != directory:
            raise StorageError("Unexpected local workspace path.")
        paths = sorted(
            (path for path in directory.glob("*.json") if re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", path.stem)
             and not path.is_symlink()),
            key=lambda path: path.stat().st_mtime_ns,
            reverse=True,
        )
        return [UUID(path.stem) for path in paths[:limit]]

    def save_draft(self, draft: Draft) -> None:
        directory = self.data_directory / "articles" / "drafts"
        if directory.resolve() != directory:
            raise StorageError("Unexpected draft directory.")
        directory.mkdir(parents=True, exist_ok=True)
        markdown_path = directory / f"{draft.draft_id}.md"
        metadata_path = markdown_path.with_suffix(".json")
        if any(path.exists() or path.is_symlink() for path in (
            markdown_path, metadata_path, metadata_path.with_suffix(".sha256"),
        )):
            raise StorageError("Draft revision already exists.")
        with markdown_path.open("xb") as file:
            file.write(draft.markdown.encode("utf-8"))
        self._save_json(metadata_path, draft.model_dump(mode="json"))

    def load_draft(self, draft_id: UUID) -> Draft:
        directory = self.data_directory / "articles" / "drafts"
        path = directory / f"{draft_id}.json"
        if directory.resolve() != directory or any(item.is_symlink() for item in (
            path, path.with_suffix(".sha256"), path.with_suffix(".md"),
        )):
            raise StorageError("Unexpected draft path.")
        try:
            draft = Draft.model_validate(self._load_json(path))
        except ValidationError as exc:
            raise StorageError("Stored draft failed validation.") from exc
        saved_markdown = self._read_bounded(path.with_suffix(".md"), 56000)
        if draft.draft_id != draft_id or saved_markdown != draft.markdown.encode("utf-8"):
            raise StorageError("Draft revision failed integrity verification.")
        return draft
