"""Trust-boundary and provider failure tests for research."""

from threading import Event
from uuid import UUID

import anyio
import httpx
import pytest

from src import api, llm
from src.schemas.research import ModelAnalysis
from src.storage import JSONStorage, StorageError

pytestmark = pytest.mark.anyio


@pytest.mark.parametrize("analysis", [
    {"summary": {"text": "Fabricated source.", "citations": ["S99"]}, "findings": []},
    {"summary": {"text": "Unsupported CVE-2026-9999.", "citations": ["S1"]}, "findings": []},
    {"summary": {"text": "Direct URL.", "citations": ["https://example.org/fake"]}, "findings": []},
    {"summary": {"text": "Unexpected tool.", "citations": [], "url": "https://example.org/"}, "findings": []},
    {"summary": {"text": "", "citations": []}, "findings": []},
    {"summary": {"text": "Duplicate.", "citations": ["S1", "S1"]}, "findings": []},
    {"summary": {"text": "Unsupported.", "citations": []}, "findings": [
        {"text": "Too many.", "citations": [], "category": "impact"},
    ] * 19},
    '{"summary":{},"summary":{},"findings":[]}',
    "not JSON",
])
async def test_fabricated_citations_or_malformed_response_are_not_saved(research_workspace, analysis):
    workspace = research_workspace
    workspace.route.respond(json=workspace.response(analysis))
    response = await workspace.client.post("/research", json=workspace.payload)
    assert response.status_code == 502
    assert "example.org" not in response.text
    assert not (workspace.storage.data_directory / "research").exists()


@pytest.mark.parametrize("status,content", [("incomplete", "output_text"), ("completed", "refusal")])
async def test_incomplete_or_refused_response_fails_closed(research_workspace, status, content):
    workspace = research_workspace
    workspace.route.respond(json=workspace.response(status=status, content_type=content))
    assert (await workspace.client.post("/research", json=workspace.payload)).status_code == 502


async def test_provider_tool_output_cannot_trigger_an_action(research_workspace):
    workspace = research_workspace
    output = workspace.response()
    output["output"] = [{"type": "function_call", "name": "publish"}]
    workspace.route.respond(json=output)
    assert (await workspace.client.post("/research", json=workspace.payload)).status_code == 502
    assert not (workspace.storage.data_directory / "research").exists()


@pytest.mark.parametrize("setting", ["missing", "invalid", "unreadable"])
async def test_missing_or_invalid_configuration_never_calls_provider(research_workspace, monkeypatch, setting):
    workspace = research_workspace
    if setting == "missing":
        monkeypatch.setattr(llm, "dotenv_values", lambda *args, **kwargs: {})
    elif setting == "invalid":
        monkeypatch.setenv("OPENAI_API_KEY", "invalid\r\nvalue")
    else:
        def fail(*args, **kwargs):
            raise OSError("private configuration path")
        monkeypatch.setattr(llm, "dotenv_values", fail)
    response = await workspace.client.post("/research", json=workspace.payload)
    assert response.status_code == 503
    assert not workspace.route.called
    assert "private configuration path" not in response.text


@pytest.mark.parametrize("settings", [{"ai": {"enabled": False}}, {"ai": []}])
async def test_disabled_research_never_calls_provider(research_workspace, monkeypatch, settings):
    monkeypatch.setattr("src.agents.research.load_settings", lambda: settings)
    response = await research_workspace.client.post("/research", json=research_workspace.payload)
    assert response.status_code == 503
    assert not research_workspace.route.called


@pytest.mark.parametrize("failure,calls", [(401, 1), (429, 2), (500, 2), ("timeout", 2), (302, 1)])
async def test_provider_failures_are_sanitized_and_bounded(research_workspace, failure, calls):
    workspace = research_workspace
    if failure == "timeout":
        workspace.route.mock(side_effect=httpx.ReadTimeout("private provider details"))
    else:
        workspace.route.respond(
            failure, json={"error": {"message": "private provider details"}},
            headers={"Retry-After": "0.01", "Location": "https://example.org/"},
        )
    response = await workspace.client.post("/research", json=workspace.payload)
    assert response.status_code == 503
    assert workspace.route.call_count == calls
    assert "private provider details" not in response.text
    assert not (workspace.storage.data_directory / "research").exists()


async def test_cross_origin_simple_posts_and_invalid_requests_are_rejected(research_workspace):
    workspace = research_workspace
    assert (await workspace.client.post("/research", json=workspace.payload, headers={
        "X-ThreatLens-Research": "", "Origin": "https://example.org",
    })).status_code == 403
    assert (await workspace.client.post("/research", content="text")).status_code == 415
    assert (await workspace.client.post("/research", content=b" " * 4100, headers={
        "Content-Type": "application/json",
    })).status_code == 413
    for body in ({}, {"topic": "ex", "publish": True}, {"record_ids": [str(UUID(int=1))]}, {"topic": "x" * 501}):
        assert (await workspace.client.post("/research", json=body)).status_code == 422
    assert not workspace.route.called


async def test_stale_or_unauthorized_records_are_not_sent(research_workspace, monkeypatch):
    workspace = research_workspace
    assert (await workspace.client.post("/research", json={**workspace.payload, "snapshot": "stale"})).status_code == 409
    assert (await workspace.client.post("/research", json={**workspace.payload, "record_ids": [str(UUID(int=99))]})).status_code == 409
    monkeypatch.setattr("src.agents.research.load_sources", lambda: {"cisa_kev": {"enabled": False}})
    assert (await workspace.client.post("/research", json=workspace.payload)).status_code == 409
    assert not workspace.route.called


async def test_storage_failure_leaks_no_details(research_workspace, monkeypatch):
    def unavailable(*args):
        raise StorageError("private local path")

    monkeypatch.setattr(JSONStorage, "save_research", unavailable)
    response = await research_workspace.client.post("/research", json=research_workspace.payload)
    assert response.status_code == 503
    assert "private local path" not in response.text


async def test_input_budget_prevents_model_call(research_workspace):
    with pytest.raises(llm.AIUnavailable, match="size budget"):
        llm.get_ai_client().structured_response("instructions", {"topic": "x" * 16001}, ModelAnalysis)
    assert not research_workspace.route.called


async def test_one_research_request_runs_at_a_time(research_workspace, monkeypatch):
    workspace = research_workspace
    entered = Event()
    release = Event()
    original = api.research

    def blocked(*args, **kwargs):
        entered.set()
        if not release.wait(3):
            raise RuntimeError("Test did not release research.")
        return original(*args, **kwargs)

    async def start():
        assert (await workspace.client.post("/research", json=workspace.payload)).status_code == 201

    monkeypatch.setattr(api, "research", blocked)
    async with anyio.create_task_group() as group:
        group.start_soon(start)
        try:
            assert await anyio.to_thread.run_sync(entered.wait, 2)
            assert (await workspace.client.post("/research", json=workspace.payload)).status_code == 429
        finally:
            release.set()
