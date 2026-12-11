"""Persistent library workflows and passive access."""

import json
from datetime import date
from uuid import uuid4

import httpx
import pytest

from src.api import create_app
from src.schemas.intelligence import CISACatalog
from src.storage import JSONStorage

pytestmark = pytest.mark.anyio


def saved_files(root):
    return {
        path.relative_to(root): path.read_bytes()
        for category in ("raw", "processed", "research")
        for path in (root / category).glob("*")
        if path.is_file()
    }


async def test_library_links_and_downloads_never_call_ai(research_workspace):
    workspace = research_workspace
    client = workspace.client
    snapshot = workspace.snapshot.name
    collection_url = f"/library/processed/{snapshot}"
    assert (await client.get("/library", params={"q": "CVE-2026-1234", "source": "nvd"})).json()["total"] == 1
    assert (await client.get("/library", params={"q": "unmatched"})).json()["total"] == 0
    assert (await client.get("/library", params={"day": "2000-01-01"})).json()["total"] == 0
    day = date.fromisoformat(snapshot.split("_")[1][:8])
    assert (await client.get("/library", params={"day": day.isoformat()})).json()["total"] == 1
    assert (await client.get(collection_url)).json()["count"] == 3
    assert (await client.get(collection_url + "/download")).content == workspace.snapshot.read_bytes()
    assert not workspace.route.called

    def respond(request):
        if json.loads(request.content)["text"]["format"]["name"] == "WrittenArticle":
            result = workspace.response({
                "title": "Defensive brief", "markdown": "## Impact\n\nReview the source [S1].", "citations": ["S1"],
            })
        else:
            result = workspace.response()
        result["usage"] = {"input_tokens": 42, "output_tokens": 11, "total_tokens": 53}
        return httpx.Response(200, json=result)

    workspace.route.mock(side_effect=respond)
    research = (await client.post("/research", json={
        **workspace.payload, "topic": "Widget patch evidence",
    })).json()
    assert research["snapshot"] == snapshot
    assert research["usage"] == {"calls": 1, "input_tokens": 42, "output_tokens": 11}
    research_url = f'/library/research/{research["research_id"]}.json'
    listing = (await client.get("/library", params={"q": "patch evidence", "source": "cisa_kev"})).json()
    assert listing["entries"][0]["category"] == "research"
    assert (await client.get(research_url)).json()["content"] == research
    assert (await client.get(research_url + "/download")).json() == research
    assert (await client.get(collection_url)).json()["research"][0]["id"] == f'{research["research_id"]}.json'
    assert workspace.route.call_count == 1

    generated = await client.post("/writing", json={
        "request_id": str(uuid4()), "format": "technical_brief", "research_id": research["research_id"],
    })
    assert generated.status_code == 201
    draft_id = generated.json()["draft_id"]
    for expected in ("draft", "finished", "published"):
        articles = (await client.get(research_url)).json()["articles"]
        assert [(article["draft_id"], article["status"]) for article in articles] == [(draft_id, expected)]
        assert (await client.get(collection_url)).json()["articles"] == articles
        detail = (await client.get(f"/review/{draft_id}")).json()
        if expected == "draft":
            assert (await client.post("/review/decision", json={
                "draft_id": draft_id, "sha256": detail["sha256"], "decision": "approve",
            })).status_code == 200
        if expected == "finished":
            assert (await client.post("/review/publish", json={
                "draft_id": draft_id, "sha256": detail["sha256"], "confirmed": True,
            })).status_code == 200
    assert workspace.route.call_count == 2


async def test_backup_restore_exact_and_idempotent(research_workspace, tmp_path):
    workspace = research_workspace
    raw = workspace.storage.save_cisa_catalog(CISACatalog.model_validate({
        "title": "Synthetic CISA catalog", "catalogVersion": "fixture",
        "dateReleased": "2026-12-08T00:00:00Z", "count": 0, "vulnerabilities": [],
    }))
    raw_url = f"/library/raw/{raw.name}"
    catalogs = (await workspace.client.get("/library", params={"category": "raw", "source": "cisa_kev"})).json()
    assert [(entry["id"], entry["count"]) for entry in catalogs["entries"]] == [(raw.name, 0)]
    assert (await workspace.client.get(raw_url)).json()["count"] == 0
    assert (await workspace.client.get(raw_url + "/download")).content == raw.read_bytes()
    partial = (await workspace.client.get(raw_url + "/backup")).json()
    assert [(entry["category"], entry["name"]) for entry in partial["entries"]] == [("raw", raw.name)]
    result = await workspace.client.post("/research", json=workspace.payload)
    assert result.status_code == 201
    backup = await workspace.client.get("/library/backup")
    assert backup.status_code == 200
    assert "attachment" in backup.headers["content-disposition"]
    destination = tmp_path / "restored"
    transport = httpx.ASGITransport(app=create_app(destination))
    async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
        assert (await client.post("/library/restore", json=backup.json())).status_code == 403
        for expected in ({"restored": 3, "already_present": 0}, {"restored": 0, "already_present": 3}):
            restored = await client.post("/library/restore", json=backup.json(), headers={"x-threatlens-research": "1"})
            assert restored.json() == expected
    assert saved_files(destination) == saved_files(workspace.storage.data_directory)
    assert JSONStorage(destination).latest_intelligence()[0] == workspace.snapshot.name
    restarted = httpx.ASGITransport(app=create_app(destination))
    async with httpx.AsyncClient(transport=restarted, base_url="http://localhost") as client:
        assert (await client.get("/library")).json()["total"] == 2
    assert workspace.route.call_count == 1
