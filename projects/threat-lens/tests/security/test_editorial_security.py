"""Ensure draft routes are explicit, limited, and unable to promote articles."""

from uuid import UUID, uuid4

import pytest

from src import ai_usage
from src.storage import StorageError

pytestmark = pytest.mark.anyio


async def test_duplicate_request_ids_and_fingerprints_do_not_call_ai(research_workspace):
    workspace = research_workspace
    payload = {"request_id": str(uuid4()), "format": "public_article", "research": {"cves": ["CVE-2026-1234"]}}
    workspace.route.respond(json=workspace.response())
    # Research succeeds, but the research-shaped writer response fails and still consumes the receipt.
    assert (await workspace.client.post("/writing", json=payload)).status_code == 502
    calls = workspace.route.call_count
    assert (await workspace.client.post("/writing", json=payload)).status_code == 409
    assert (await workspace.client.post("/writing", json={**payload, "request_id": str(uuid4())})).status_code == 409
    assert workspace.route.call_count == calls
    assert len(list((workspace.storage.data_directory / "research").glob("*.json"))) == 1


@pytest.mark.parametrize("limit", ["DAILY_CALLS", "DAILY_REQUESTS"])
async def test_daily_limits_block_provider(research_workspace, monkeypatch, limit):
    monkeypatch.setattr(ai_usage, limit, 1)
    workspace = research_workspace
    assert (await workspace.client.post("/research", json=workspace.payload)).status_code == 201
    assert (await workspace.client.post("/research", json={"topic": "Different"})).status_code == 429
    assert workspace.route.call_count == 1


async def test_unsafe_paths_promotion_and_unrequested_http_never_call_ai(research_workspace):
    workspace = research_workspace
    for path in ("/writing", "/writing/edit", "/editorial/ai", "/drafts/manual"):
        assert (await workspace.client.get(path)).status_code == (422 if path == "/drafts/manual" else 405)
        assert (await workspace.client.post(path, json={}, headers={"X-ThreatLens-Research": ""})).status_code == 403
    assert (await workspace.client.get("/drafts/bad-id")).status_code == 422
    assert (await workspace.client.post("/writing", json={"request_id": str(uuid4()), "format": "public_article"})).status_code == 422
    assert (await workspace.client.post("/writing", json={
        "request_id": str(uuid4()), "format": "public_article", "research": {"cves": ["not-a-cve"]},
    })).status_code == 422
    assert (await workspace.client.post("/research", json=workspace.payload, headers={"X-ThreatLens-Request-Id": "bad"})).status_code == 422
    assert (await workspace.client.post("/writing", json={
        "request_id": str(uuid4()), "format": "public_article",
        "research": {"topic": "widget", "snapshot": "old", "record_ids": [str(UUID(int=1))]},
    })).status_code == 409
    assert (await workspace.client.post("/drafts/finished", json={})).status_code == 405
    assert (await workspace.client.post("/drafts/published", json={})).status_code == 405
    assert not workspace.route.called


@pytest.mark.parametrize("title, body, citations", [
    ("Brief", "Use [S99].", ["S99"]),
    ("Brief", "Use [S1].", []),
    ("Brief", "Use [S1].", ["S1", "S1"]),
    ("Brief", "A claim about CVE-2026-9999.", []),
    ("Brief", "<b>HTML is not allowed</b>", []),
    ("Brief", "![image][S1]", ["S1"]),
    ("Multi\nline", "Article", []),
])
async def test_writer_rejects_unvalidated_markdown(research_workspace, title, body, citations):
    workspace = research_workspace
    research = (await workspace.client.post("/research", json=workspace.payload)).json()
    workspace.route.respond(json=workspace.response({"title": title, "markdown": body, "citations": citations}))
    response = await workspace.client.post("/writing", json={
        "request_id": str(uuid4()), "format": "public_article", "research_id": research["research_id"],
    })
    assert response.status_code == 502
    assert not (workspace.storage.data_directory / "articles" / "drafts").exists()


async def test_article_storage_prevents_overwrite_and_detects_modified_markdown(research_workspace):
    workspace = research_workspace
    research = (await workspace.client.post("/research", json=workspace.payload)).json()
    workspace.route.respond(json=workspace.response({"title": "Brief", "markdown": "Use [S1].", "citations": ["S1"]}))
    response = await workspace.client.post("/writing", json={
        "request_id": str(uuid4()), "format": "public_article", "research_id": research["research_id"],
    })
    identifier = UUID(response.json()["draft_id"])
    saved = workspace.storage.load_draft(identifier)
    with pytest.raises(StorageError, match="already exists"):
        workspace.storage.save_draft(saved)
    path = workspace.storage.data_directory / "articles" / "drafts" / f"{identifier}.md"
    path.write_text("Tampered", encoding="utf-8")
    assert (await workspace.client.get(f"/drafts/{identifier}")).status_code == 503
    invalid_id = uuid4()
    workspace.storage._save_json(path.parent / f"{invalid_id}.json", {"invalid": True})
    assert (await workspace.client.get(f"/drafts/{invalid_id}")).status_code == 503


async def test_redirected_workspace_paths_never_call_ai(research_workspace, monkeypatch):
    workspace = research_workspace
    root = workspace.storage.data_directory
    original = type(root).resolve

    def resolve(path, *args, **kwargs):
        if path == root / "articles":
            return root / "redirected"
        return original(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(type(root), "resolve", resolve)
        assert (await workspace.client.post("/research", json=workspace.payload)).status_code == 503
    assert not workspace.route.called

    def resolve_draft(path, *args, **kwargs):
        if path == root / "articles" / "drafts":
            return root / "redirected"
        return original(path, *args, **kwargs)

    monkeypatch.setattr(type(root), "resolve", resolve_draft)
    assert (await workspace.client.get("/editorial")).status_code == 503
    assert (await workspace.client.get(f"/drafts/{uuid4()}")).status_code == 503
