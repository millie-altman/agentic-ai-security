"""Loopback endpoints for local intelligence and research."""

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from src.agents.research import ResearchSelectionError, research
from src.agents.writing import write_draft
from src.ai_usage import AIRequestRejected, AIUsage
from src.citations import CitationError, revise_markdown
from src.collectors.http import CollectionError, decode_json
from src.config_loader import ConfigurationError
from src.llm import AIUnavailable, InvalidAIResponse
from src.normalizers.changes import compare_records
from src.library import (
    Backup, BackupConflict, Category, MAX_BACKUP_BYTES, export_backup,
    list_entries, original_content, read_entry, restore_backup,
)
from src.review import ArticleReview, ReviewConflict
from src.schemas.intelligence import IntelligenceRecord, IntelligenceType, RansomwareAssociation, SeverityLevel
from src.schemas.research import ResearchRequest, ResearchResult
from src.schemas.writing import Draft, EditRequest, ManualEdit, PublicationConfirmation, ReviewDecision, WriteRequest
from src.storage import JSONStorage, StorageError
from src.workflow import PipelineError, run_full_pipeline

MAX_RESEARCH_REQUEST_BYTES = 4096
MAX_EDITORIAL_REQUEST_BYTES = 100_000


class AIControl(BaseModel):
    enabled: bool = Field(strict=True)


class RefreshRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SnapshotAnalysisRequest(RefreshRequest):
    topic: str = Field(default="", max_length=500)


async def parse_action(request: Request, schema, limit=MAX_EDITORIAL_REQUEST_BYTES):
    origin = request.headers.get("origin")
    if origin is not None and origin != f"{request.url.scheme}://{request.url.netloc}":
        raise HTTPException(403, "This action requires a same-origin request.")
    if request.headers.get("x-threatlens-research") != "1":
        raise HTTPException(403, "This action requires an explicit local request.")
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(415, "This action requires a JSON request.")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            raise HTTPException(413, "The request is too large.")
        body.extend(chunk)
    try:
        return schema.model_validate(decode_json(bytes(body)))
    except (ValueError, RecursionError):
        raise HTTPException(422, "Check the request fields and try again.") from None


def kev_status(record: IntelligenceRecord) -> str:
    if record.kev_listed is False:
        return "unlisted"
    if record.kev_listed or (record.source.source_id == "cisa_kev" and record.known_exploited):
        return "listed"
    return "unknown"


class IntelligencePage(BaseModel):
    snapshot: str | None = None
    collected_at: datetime | None = None
    total: int = 0
    known_ransomware: int = 0
    matched: int = 0
    sources: dict[str, str] = Field(default_factory=dict)
    records: list[IntelligenceRecord] = Field(default_factory=list)


def create_app(data_directory: Path | None = None) -> FastAPI:
    app = FastAPI(title="ThreatLens", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    research_lock = Lock()
    collection_lock = Lock()

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/intelligence")
    def intelligence(
        q: Annotated[str, Query(max_length=100)] = "",
        source: Annotated[str, Query(max_length=60, pattern=r"^[a-z0-9_-]*$")] = "",
        limit: Annotated[int, Query(ge=1, le=100)] = 25,
        offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
        topic: IntelligenceType | None = None,
        severity: SeverityLevel | None = None,
        published_from: date | None = None,
        published_to: date | None = None,
        epss_min: Annotated[float | None, Query(ge=0, le=100)] = None,
        epss_max: Annotated[float | None, Query(ge=0, le=100)] = None,
        kev: Literal["listed", "unlisted", "unknown"] | None = None,
        sort: Literal["recent", "oldest", "title", "cvss", "epss"] = "recent",
        record_id: Annotated[list[UUID] | None, Query(max_length=8)] = None,
    ) -> IntelligencePage:
        if ((published_from and published_to and published_from > published_to)
                or (epss_min is not None and epss_max is not None and epss_min > epss_max)):
            raise HTTPException(422, "The range start must be at or below the end.")
        try:
            snapshot, records = JSONStorage(data_directory).latest_intelligence()
            if snapshot is None:
                return IntelligencePage()
        except (OSError, RuntimeError, StorageError):
            raise HTTPException(503, "No intelligence snapshot could be verified.") from None

        query = q.strip().casefold()
        selected = frozenset(record_id or ())

        def metadata_matches(record):
            published = record.source.source_published_at
            day = published.astimezone(timezone.utc).date() if published else None
            probability = record.epss.probability if record.epss else None
            return (
                (not selected or record.record_id in selected)
                and (topic is None or record.intelligence_type == topic)
                and (severity is None or record.severity == severity)
                and (published_from is None or (day is not None and day >= published_from))
                and (published_to is None or (day is not None and day <= published_to))
                and (epss_min is None or (probability is not None and probability >= epss_min / 100))
                and (epss_max is None or (probability is not None and probability <= epss_max / 100))
                and (kev is None or kev_status(record) == kev)
            )

        matches = [
            record
            for record in records
            if (not source or record.source.source_id == source)
            and metadata_matches(record)
            and any(query in value.casefold() for value in (
                record.cve_id or "", record.title, record.vendor or "",
                record.product or "", record.description,
            ))
        ]
        def record_date(record: IntelligenceRecord) -> date:
            published = record.source.source_published_at
            return record.date_added or (published.date() if published else date.min)

        matches.sort(key=lambda record: (record_date(record), record.cve_id or ""), reverse=True)
        if sort == "oldest":
            matches.sort(key=lambda record: record_date(record) if record_date(record) != date.min else date.max)
        elif sort == "title":
            matches.sort(key=lambda record: record.title.casefold())
        elif sort == "cvss":
            matches.sort(key=lambda record: record.cvss_score if record.cvss_score is not None else -1, reverse=True)
        elif sort == "epss":
            matches.sort(key=lambda record: record.epss.probability if record.epss else -1, reverse=True)
        return IntelligencePage(
            snapshot=snapshot,
            collected_at=max((record.source.collected_at for record in records), default=None),
            total=len(records),
            known_ransomware=sum(
                record.ransomware_association == RansomwareAssociation.KNOWN for record in records
            ),
            matched=len(matches),
            sources={record.source.source_id: record.source.source_name for record in records},
            records=matches[offset:offset + limit],
        )

    @contextmanager
    def workspace():
        try:
            yield JSONStorage(data_directory)
        except ReviewConflict as exc:
            raise HTTPException(409, str(exc)) from None
        except CitationError as exc:
            raise HTTPException(422, str(exc)) from None
        except (ConfigurationError, OSError, RuntimeError, StorageError, sqlite3.Error):
            raise HTTPException(503, "Local intelligence or workflow storage is unavailable.") from None

    @contextmanager
    def explicit_ai(storage, request_id, operation, data, calls):
        if not research_lock.acquire(blocking=False):
            raise HTTPException(429, "An AI request is already running.")
        try:
            with AIUsage(storage.data_directory).reserve(request_id, operation, data, calls) as usage:
                yield usage
        except AIRequestRejected as exc:
            raise HTTPException(exc.status, str(exc)) from None
        except ResearchSelectionError as exc:
            raise HTTPException(409, str(exc)) from None
        except InvalidAIResponse as exc:
            raise HTTPException(502, str(exc)) from None
        except AIUnavailable as exc:
            raise HTTPException(503, str(exc)) from None
        finally:
            research_lock.release()

    def saved_research(storage, request, snapshot, records, usage, *, overview=False):
        result = research(request, snapshot, records, overview=overview)
        result.usage = usage.model_copy()
        storage.save_research(result)
        return result

    def run_research(request: ResearchRequest, request_id: UUID):
        with workspace() as storage:
            snapshot, records = storage.latest_intelligence()
            key = {**request.model_dump(mode="json"), "current_snapshot": snapshot}
            with explicit_ai(storage, request_id, "research", key, 1) as usage:
                return saved_research(storage, request, snapshot, records, usage)

    def request_identifier(request):
        try:
            return UUID(request.headers["x-threatlens-request-id"]) if "x-threatlens-request-id" in request.headers else uuid4()
        except ValueError:
            raise HTTPException(422, "Invalid request identifier.") from None

    @app.post("/research", status_code=201)
    async def start_research(request: Request) -> ResearchResult:
        parameters = await parse_action(request, ResearchRequest, MAX_RESEARCH_REQUEST_BYTES)
        return await run_in_threadpool(run_research, parameters, request_identifier(request))

    def refresh_intelligence():
        if not collection_lock.acquire(blocking=False):
            raise HTTPException(409, "An intelligence collection is already running.")
        try:
            with workspace() as storage:
                return run_full_pipeline(storage)
        except (CollectionError, PipelineError):
            raise HTTPException(503, "Intelligence refresh failed. Previous snapshots are still available.") from None
        finally:
            collection_lock.release()

    @app.post("/intelligence/refresh", status_code=201)
    async def refresh(request: Request):
        await parse_action(request, RefreshRequest, MAX_RESEARCH_REQUEST_BYTES)
        return await run_in_threadpool(refresh_intelligence)

    def verified_collection(storage, name):
        try:
            return read_entry(storage, "processed", name)
        except StorageError:
            raise HTTPException(404, "No verified collection snapshot was found.") from None

    @app.get("/library/collections")
    def collection_ids():
        with workspace() as storage:
            return storage.library_names("processed")

    @app.get("/library/comparison")
    def compare_snapshots(
        before: Annotated[str, Query(max_length=100)], after: Annotated[str, Query(max_length=100)],
        offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
    ):
        with workspace() as storage:
            old, new = verified_collection(storage, before), verified_collection(storage, after)
            changes = compare_records(old.records, new.records)
            return {
                "counts": {kind: sum(change == kind for _, change, _ in changes)
                           for kind in ("added", "updated", "absent")},
                "records": [
                    {"id": row.record_id, "cve": row.cve_id, "title": row.title,
                     "source": row.source.source_id, "change": kind, "fields": fields}
                    for row, kind, fields in changes[offset:offset + 50]
                ],
            }

    def analyze_snapshot(name, parameters, request_id):
        with workspace() as storage:
            snapshot = verified_collection(storage, name)
            topic = parameters.topic.strip() or "Snapshot overview"
            criteria = ResearchRequest(topic=topic, snapshot=name)
            with explicit_ai(storage, request_id, "snapshot-analysis", {"snapshot": name, "topic": topic}, 1) as usage:
                return saved_research(storage, criteria, name, snapshot.records, usage, overview=True)

    @app.post("/library/processed/{name}/analyze", status_code=201)
    async def start_snapshot_analysis(name: str, request: Request) -> ResearchResult:
        parameters = await parse_action(request, SnapshotAnalysisRequest, MAX_RESEARCH_REQUEST_BYTES)
        return await run_in_threadpool(analyze_snapshot, name, parameters, request_identifier(request))

    @app.get("/editorial")
    def editorial():
        with workspace() as storage:
            saved = [storage.load_research(identifier) for identifier in storage.recent_ids("research")]
            drafts = [storage.load_draft(identifier) for identifier in storage.recent_ids("drafts")]
            return {
                "usage": AIUsage(storage.data_directory).status(),
                "research": [
                    {"research_id": item.research_id, "topic": item.topic, "cves": item.requested_cves,
                     "created_at": item.created_at} for item in saved
                ],
                "drafts": [item.model_dump(exclude={"markdown", "feedback"}) for item in drafts],
            }

    @app.get("/library")
    def library(
        q: Annotated[str, Query(max_length=100)] = "",
        source: Annotated[str, Query(max_length=60)] = "",
        day: date | None = None,
        offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
        category: Category | None = None,
    ):
        with workspace() as storage:
            return list_entries(storage, q, source, day, offset, 20, category)

    @app.get("/library/backup")
    def download_backup():
        return backup_attachment()

    @app.get("/library/{category}/{name}/backup")
    def download_entry_backup(category: Category, name: str):
        return backup_attachment((category, name))

    def backup_attachment(selection=None):
        with workspace() as storage:
            try:
                content = export_backup(storage, selection).model_dump_json()
            except (BackupConflict, StorageError):
                raise HTTPException(409, "Backup unavailable. Check snapshot integrity and backup size.") from None
            return attachment(content, "threatlens-backup.json")

    def attachment(content, name):
        return Response(content, media_type="application/json", headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "Cache-Control": "no-store",
        })

    def restore(parameters):
        with workspace() as storage:
            try:
                return restore_backup(storage, parameters)
            except BackupConflict as exc:
                raise HTTPException(409, str(exc)) from None

    @app.post("/library/restore")
    async def upload_backup(request: Request):
        return await run_in_threadpool(restore, await parse_action(request, Backup, MAX_BACKUP_BYTES))

    @app.get("/library/{category}/{name}")
    def snapshot_entry(category: Category, name: str):
        with workspace() as storage:
            try:
                item = read_entry(storage, category, name)
            except StorageError:
                raise HTTPException(404, "No verified library entry was found.") from None
            if category == "raw":
                return {"content": {**item.model_dump(exclude={"vulnerabilities"}),
                                    "records": item.vulnerabilities[:20]}, "count": item.count}
            if category == "research":
                research_ids = {item.research_id}
                result = {"content": item, "count": len(item.analysis.findings)}
            else:
                result = {"content": {"metadata": item.metadata, "records": item.records[:20]},
                          "count": len(item.records), "research": []}
                research_ids = set()
                for identifier in storage.recent_ids("research", limit=None):
                    try:
                        saved = storage.load_research(identifier)
                    except StorageError:
                        continue
                    if saved.snapshot == name:
                        research_ids.add(identifier)
                        result["research"].append({"id": f"{identifier}.json", "topic": saved.topic})
            result["articles"] = [
                article for article in ArticleReview(storage).list_articles() if article["research_id"] in research_ids
            ] if research_ids else []
            return result

    @app.get("/library/{category}/{name}/download")
    def download_entry(category: Category, name: str):
        with workspace() as storage:
            try:
                content = original_content(storage, category, name)
            except StorageError:
                raise HTTPException(404, "No verified library entry was found.") from None
            return attachment(content, name)

    def set_ai(parameters: AIControl):
        with workspace() as storage:
            return AIUsage(storage.data_directory).set_enabled(parameters.enabled)

    @app.post("/editorial/ai")
    async def toggle_ai(request: Request):
        return await run_in_threadpool(set_ai, await parse_action(request, AIControl))

    @app.get("/drafts/{draft_id}")
    def fetch_draft(draft_id: UUID) -> Draft:
        with workspace() as storage:
            return storage.load_draft(draft_id)

    def existing_research(storage, criteria, snapshot):
        for identifier in storage.recent_ids("research"):
            saved = storage.load_research(identifier)
            if (
                saved.snapshot == snapshot and saved.topic.casefold() == criteria.topic.casefold()
                and set(saved.selected_ids) == set(criteria.record_ids)
                and saved.requested_cves == criteria.cves
            ):
                return saved
        return None

    def run_writing(parameters: WriteRequest):
        with workspace() as storage:
            criteria = parameters.research
            snapshot, records = storage.latest_intelligence() if criteria else (None, [])
            if criteria and criteria.record_ids and criteria.snapshot != snapshot:
                raise HTTPException(409, "The selected research snapshot changed.")
            previous = existing_research(storage, criteria, snapshot) if criteria else storage.load_research(parameters.research_id)
            key = {**parameters.model_dump(mode="json", exclude={"request_id"}), "current_snapshot": snapshot}
            with explicit_ai(storage, parameters.request_id, "write", key, 1 if previous else 2) as usage:
                findings = previous or saved_research(storage, criteria, snapshot, records, usage)
                draft = write_draft(findings, parameters.format, parameters.instructions)
                storage.save_draft(draft)
                return draft

    @app.post("/writing", status_code=201)
    async def generate_article(request: Request) -> Draft:
        parameters = await parse_action(request, WriteRequest)
        if (parameters.research_id is None) == (parameters.research is None):
            raise HTTPException(422, "Choose existing research or enter a topic or CVEs.")
        return await run_in_threadpool(run_writing, parameters)

    def revise(parameters: EditRequest):
        with workspace() as storage:
            previous = storage.load_draft(parameters.draft_id)
            review = ArticleReview(storage)
            review.check_revision(previous)
            findings = storage.load_research(previous.research_id)
            key = parameters.model_dump(mode="json", exclude={"request_id"})
            with explicit_ai(storage, parameters.request_id, "revise", key, 1):
                draft = write_draft(findings, previous.format, "", previous, parameters.markdown, parameters.feedback)
                review.revise(previous, draft)
                return draft

    @app.post("/writing/edit", status_code=201)
    async def edit_article(request: Request) -> Draft:
        return await run_in_threadpool(revise, await parse_action(request, EditRequest))

    def save_manual(parameters: ManualEdit):
        with workspace() as storage:
            previous = storage.load_draft(parameters.draft_id)
            research_result = storage.load_research(previous.research_id)
            draft = previous.model_copy(update={
                "draft_id": uuid4(), "previous_id": previous.draft_id,
                "created_at": datetime.now(timezone.utc),
                "markdown": revise_markdown(parameters.markdown, previous.markdown, research_result),
                "origin": "manual_revision", "feedback": "",
            })
            ArticleReview(storage).revise(previous, draft)
            return draft

    @app.post("/drafts/manual", status_code=201)
    async def manual_edit(request: Request) -> Draft:
        return await run_in_threadpool(save_manual, await parse_action(request, ManualEdit))

    @app.get("/review")
    def review_articles():
        with workspace() as storage:
            return {"articles": ArticleReview(storage).list_articles()}

    @app.get("/review/{draft_id}")
    def review_detail(draft_id: UUID):
        with workspace() as storage:
            return ArticleReview(storage).detail(draft_id)

    def decide(parameters: ReviewDecision):
        with workspace() as storage:
            return ArticleReview(storage).decide(parameters)

    @app.post("/review/decision")
    async def review_decision(request: Request):
        return await run_in_threadpool(decide, await parse_action(request, ReviewDecision))

    def mark_published(parameters: PublicationConfirmation):
        with workspace() as storage:
            return ArticleReview(storage).publish(parameters)

    @app.post("/review/publish")
    async def confirm_publication(request: Request):
        return await run_in_threadpool(mark_published, await parse_action(request, PublicationConfirmation))

    return app


app = create_app()
