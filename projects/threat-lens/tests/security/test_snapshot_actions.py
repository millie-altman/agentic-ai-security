"""Verify explicit collection and AI boundaries for snapshot controls."""

from threading import Event
from uuid import UUID

import anyio
import pytest

from src import api
from src.collectors.http import CollectionError
from src.workflow import PipelineError

pytestmark = pytest.mark.anyio


async def test_snapshot_comparison_validates_both_inputs_without_actions(research_workspace, monkeypatch):
    w = research_workspace
    newer = w.storage.save_intelligence([
        w.records[0].model_copy(update={"description": "Revised information."}),
        w.records[1],
        w.records[2].model_copy(update={"record_id": UUID("8ff5daa0-2a0e-488d-a922-33e3a397f9e0")}),
    ])
    collected = []
    monkeypatch.setattr(api, "run_full_pipeline", lambda storage: collected.append(storage))
    snapshots = (await w.client.get("/library/collections")).json()
    assert set(snapshots) == {newer.name, w.snapshot.name}
    params = {"before": w.snapshot.name, "after": newer.name}
    comparison = (await w.client.get("/library/comparison", params=params)).json()
    assert comparison["counts"] == {"added": 1, "updated": 1, "absent": 1}
    updated = next(row for row in comparison["records"] if row["change"] == "updated")
    assert updated["fields"] == ["description"] and updated["source"] == "cisa_kev"
    assert (await w.client.get("/library/comparison", params={**params, "before": "../private.json"})).status_code == 404
    newer.write_bytes(b"[]")
    assert (await w.client.get("/library/comparison", params=params)).status_code == 404
    assert (await w.client.get(f"/library/processed/{w.snapshot.name}")).status_code == 200
    assert (await w.client.get("/intelligence")).status_code == 200
    assert not collected and not w.route.called


async def test_refresh_requires_explicit_post_and_calls_pipeline_only(research_workspace, monkeypatch):
    w = research_workspace
    entered = Event()
    release = Event()
    collected = []

    def collect(storage):
        assert storage.data_directory == w.storage.data_directory
        collected.append(storage.data_directory)
        entered.set()
        if not release.wait(5):
            raise RuntimeError("Test did not release collection.")
        return {"status": "PARTIAL"}

    monkeypatch.setattr(api, "run_full_pipeline", collect)
    url = "/intelligence/refresh"
    assert (await w.client.get(url)).status_code == 405
    assert (await w.client.post(url, json={"url": "https://example.test"})).status_code == 422
    assert (await w.client.post(url, json={}, headers={"x-threatlens-research": "0"})).status_code == 403

    async def start():
        response = await w.client.post(url, json={})
        assert response.status_code == 201 and response.json() == {"status": "PARTIAL"}

    async with anyio.create_task_group() as group:
        group.start_soon(start)
        try:
            assert await anyio.to_thread.run_sync(entered.wait, 3)
            assert (await w.client.post(url, json={})).status_code == 409
        finally:
            release.set()
    assert len(collected) == 1 and not w.route.called


@pytest.mark.parametrize("error", [CollectionError, PipelineError])
async def test_refresh_errors_are_sanitized(research_workspace, monkeypatch, error):
    def fail(storage):
        raise error("private source details")

    monkeypatch.setattr(api, "run_full_pipeline", fail)
    w = research_workspace
    result = await w.client.post("/intelligence/refresh", json={})
    assert result.status_code == 503 and "private" not in result.text
    assert (await w.client.get("/intelligence")).json()["snapshot"] == w.snapshot.name
    assert not w.route.called


async def test_explicit_ai_snapshot_analysis_uses_selected_historical_evidence(research_workspace):
    w = research_workspace
    newer = w.storage.save_intelligence([])
    url = f"/library/processed/{w.snapshot.name}/analyze"
    assert (await w.client.get(url)).status_code == 405
    assert (await w.client.post(url, json={}, headers={"x-threatlens-research": "0"})).status_code == 403
    assert (await w.client.post(url, json={}, headers={"x-threatlens-request-id": "invalid"})).status_code == 422
    newer.write_bytes(b"corrupt snapshot")
    assert (await w.client.post(f"/library/processed/{newer.name}/analyze", json={})).status_code == 404
    assert not w.route.called

    result = await w.client.post(url, json={})
    assert result.status_code == 201, result.text
    analysis = result.json()
    assert analysis["snapshot"] == w.snapshot.name
    assert analysis["evidence"] and analysis["usage"]["calls"] == 1
    assert (await w.client.get(f'/library/research/{analysis["research_id"]}.json')).status_code == 200
    assert (await w.client.post(url, json={})).status_code == 409
    assert w.route.call_count == 1

    await w.client.post("/editorial/ai", json={"enabled": False})
    assert (await w.client.post(url, json={"topic": "New topic"})).status_code == 503
    assert w.route.call_count == 1
