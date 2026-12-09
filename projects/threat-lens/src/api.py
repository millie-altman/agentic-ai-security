"""Loopback endpoints for local intelligence and research."""

import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from src.agents.research import ResearchSelectionError, research
from src.agents.writing import write_draft
from src.ai_usage import AIRequestRejected, AIUsage
from src.collectors.http import decode_json
from src.config_loader import ConfigurationError
from src.llm import AIUnavailable, InvalidAIResponse
from src.review import ArticleReview, ReviewConflict
from src.schemas.intelligence import IntelligenceRecord, RansomwareAssociation
from src.schemas.research import ResearchRequest, ResearchResult
from src.schemas.writing import Draft, EditRequest, ManualEdit, PublicationConfirmation, ReviewDecision, WriteRequest
from src.storage import JSONStorage, StorageError

SNAPSHOT_NAME = re.compile(r"intelligence_[0-9]{8}T[0-9]{12}Z_[a-f0-9]{32}\.json")
MAX_RESEARCH_REQUEST_BYTES = 4096
MAX_EDITORIAL_REQUEST_BYTES = 100_000


class AIControl(BaseModel):
    enabled: bool = Field(strict=True)


async def parse_action(request: Request, schema, limit=MAX_EDITORIAL_REQUEST_BYTES):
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


class IntelligencePage(BaseModel):
    snapshot: str | None = None
    collected_at: datetime | None = None
    total: int = 0
    known_ransomware: int = 0
    matched: int = 0
    sources: dict[str, str] = Field(default_factory=dict)
    records: list[IntelligenceRecord] = Field(default_factory=list)


def latest_intelligence(storage: JSONStorage) -> tuple[str | None, list[IntelligenceRecord]]:
    directory = storage.processed_directory
    if directory.resolve() != directory:
        raise StorageError("Unexpected snapshot directory.")
    latest = max(
        (path for path in directory.iterdir() if SNAPSHOT_NAME.fullmatch(path.name)),
        default=None,
    )
    if latest is None:
        return None, []
    if latest.resolve() != latest or latest.with_suffix(".sha256").is_symlink():
        raise StorageError("Unexpected snapshot path.")
    return latest.name, storage.load_intelligence(latest)


def create_app(data_directory: Path | None = None) -> FastAPI:
    app = FastAPI(title="ThreatLens", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    research_lock = Lock()

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/intelligence")
    def intelligence(
        q: Annotated[str, Query(max_length=100)] = "",
        source: Annotated[str, Query(max_length=60, pattern=r"^[a-z0-9_-]*$")] = "",
        limit: Annotated[int, Query(ge=1, le=100)] = 25,
        offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
    ) -> IntelligencePage:
        try:
            snapshot, records = latest_intelligence(JSONStorage(data_directory))
            if snapshot is None:
                return IntelligencePage()
        except (OSError, RuntimeError, StorageError):
            raise HTTPException(503, "The latest intelligence snapshot could not be verified.") from None

        query = q.strip().casefold()
        matches = [
            record
            for record in records
            if (not source or record.source.source_id == source)
            and any(query in value.casefold() for value in (
                record.cve_id or "", record.title, record.vendor or "",
                record.product or "", record.description,
            ))
        ]
        def record_date(record: IntelligenceRecord) -> date:
            published = record.source.source_published_at
            return record.date_added or (published.date() if published else date.min)

        matches.sort(key=lambda record: (record_date(record), record.cve_id or ""), reverse=True)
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
        except (ConfigurationError, OSError, RuntimeError, StorageError, sqlite3.Error):
            raise HTTPException(503, "Local intelligence or workflow storage is unavailable.") from None

    @contextmanager
    def explicit_ai(storage, request_id, operation, data, calls):
        if not research_lock.acquire(blocking=False):
            raise HTTPException(429, "An AI request is already running.")
        try:
            with AIUsage(storage.data_directory).reserve(request_id, operation, data, calls):
                yield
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

    def saved_research(storage, request, snapshot, records):
        result = research(request, snapshot, records)
        storage.save_research(result)
        return result

    def run_research(request: ResearchRequest, request_id: UUID):
        with workspace() as storage:
            snapshot, records = latest_intelligence(storage)
            key = {**request.model_dump(mode="json"), "current_snapshot": snapshot}
            with explicit_ai(storage, request_id, "research", key, 1):
                return saved_research(storage, request, snapshot, records)

    @app.post("/research", status_code=201)
    async def start_research(request: Request) -> ResearchResult:
        parameters = await parse_action(request, ResearchRequest, MAX_RESEARCH_REQUEST_BYTES)
        try:
            request_id = UUID(request.headers["x-threatlens-request-id"]) if "x-threatlens-request-id" in request.headers else uuid4()
        except ValueError:
            raise HTTPException(422, "Invalid request identifier.") from None
        return await run_in_threadpool(run_research, parameters, request_id)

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
            snapshot, records = latest_intelligence(storage) if criteria else (None, [])
            if criteria and criteria.record_ids and criteria.snapshot != snapshot:
                raise HTTPException(409, "The selected research snapshot changed.")
            previous = existing_research(storage, criteria, snapshot) if criteria else storage.load_research(parameters.research_id)
            key = {**parameters.model_dump(mode="json", exclude={"request_id"}), "current_snapshot": snapshot}
            with explicit_ai(storage, parameters.request_id, "write", key, 1 if previous else 2):
                findings = previous or saved_research(storage, criteria, snapshot, records)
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
            if previous.markdown == parameters.markdown:
                raise ReviewConflict("The Markdown has no changes to save.")
            draft = previous.model_copy(update={
                "draft_id": uuid4(), "previous_id": previous.draft_id,
                "created_at": datetime.now(timezone.utc), "markdown": parameters.markdown,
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
