"""Explicit research, generation, revisions, and usage with a mocked provider."""

import json
from uuid import uuid4

import httpx
import pytest

pytestmark = pytest.mark.anyio


def provider(workspace, request):
    body = json.loads(request.content)
    if body["text"]["format"]["name"] == "WrittenArticle":
        response = workspace.response({
            "title": "# Defensive brief",
            "markdown": "# Defensive brief\n\n# Impact\n\n### Context\n\n#### Details\n\nReview the source [S1].",
            "citations": ["S1"],
        })
    else:
        response = workspace.response()
    response["usage"] = {"input_tokens": 42, "output_tokens": 11, "total_tokens": 53}
    return httpx.Response(200, json=response)


async def generate(workspace):
    workspace.route.mock(side_effect=lambda request: provider(workspace, request))
    response = await workspace.client.post("/writing", json={
        "request_id": str(uuid4()), "format": "technical_brief",
        "research": {"cves": ["cve-2026-1234", "CVE-2026-4321"]}, "instructions": "Keep it concise.",
    })
    assert response.status_code == 201, response.text
    return response.json()


async def test_combined_reuses_and_tracks_usage(research_workspace):
    workspace = research_workspace
    draft = await generate(workspace)
    assert workspace.route.call_count == 2
    assert draft["status"] == "draft"
    assert draft["title"] == "Defensive brief"
    assert [line for line in draft["markdown"].splitlines() if line.startswith("#")] == [
        "# Defensive brief", "## Impact", "### Context", "### Details", "## References",
    ]
    source = str(workspace.records[0].source.source_url)
    assert f"[S1]: <{source}>" in draft["markdown"]
    assert (workspace.storage.data_directory / "articles" / "drafts" / f'{draft["draft_id"]}.md').exists()
    listed = (await workspace.client.get("/editorial")).json()
    assert listed["usage"]["input_tokens"] == 84 and listed["usage"]["output_tokens"] == 22
    assert listed["usage"]["reserved_calls"] == 2 and listed["usage"]["requests"] == 1
    assert listed["research"][0]["cves"] == ["CVE-2026-1234", "CVE-2026-4321"]
    assert (await workspace.client.get("/drafts/" + draft["draft_id"])).json() == draft
    for payload in [
        {"format": "public_article", "research": {"cves": ["CVE-2026-4321", "CVE-2026-1234"]}},
        {"format": "executive_summary", "research_id": draft["research_id"]},
    ]:
        response = await workspace.client.post("/writing", json={"request_id": str(uuid4()), **payload})
        assert response.status_code == 201
        assert response.json()["research_id"] == draft["research_id"]
    assert workspace.route.call_count == 4
    response = await workspace.client.post("/writing", json={
        "request_id": str(uuid4()), "format": "technical_brief",
        "research": {"topic": "Different Widget research", "cves": ["CVE-2026-1234"]},
    })
    assert response.status_code == 201 and response.json()["research_id"] != draft["research_id"]
    assert workspace.route.call_count == 6


async def test_manual_edit_load_and_disable_never_call_model(research_workspace):
    workspace = research_workspace
    assert (await workspace.client.get("/editorial")).status_code == 200
    assert not workspace.route.called
    article = await generate(workspace)
    calls = workspace.route.call_count
    assert (await workspace.client.post("/editorial/ai", json={"enabled": False})).json()["enabled"] is False
    response = await workspace.client.post("/drafts/manual", json={
        "draft_id": article["draft_id"], "markdown": "# Manual change\n\nSecond paragraph.",
    })
    assert response.status_code == 201
    changed = response.json()
    assert changed["origin"] == "manual_revision" and changed["previous_id"] == article["draft_id"]
    assert changed["markdown"].startswith("# Manual change\n\nSecond paragraph.\n\n## References")
    assert "[S1]: <https://" in changed["markdown"]
    assert (await workspace.client.get("/drafts/" + article["draft_id"])).json()["markdown"] == article["markdown"]
    assert (await workspace.client.get("/editorial")).status_code == 200
    assert (await workspace.client.post("/research", json={"topic": "CVE-2026-1234"})).status_code == 503
    assert workspace.route.call_count == calls
    assert (await workspace.client.post("/editorial/ai", json={"enabled": True})).json()["enabled"] is True
    revised = await workspace.client.post("/writing/edit", json={
        "request_id": str(uuid4()), "draft_id": changed["draft_id"],
        "markdown": changed["markdown"], "feedback": "Reduce duplication.",
    })
    assert revised.status_code == 201
    assert revised.json()["origin"] == "ai_revision"
    assert revised.json()["feedback"] == "Reduce duplication."
    assert workspace.route.call_count == calls + 1
    sent = json.loads(json.loads(workspace.route.calls.last.request.content)["input"])
    assert sent["previous_draft"] == "# Manual change\n\nSecond paragraph."
    assert sent["feedback"] == "Reduce duplication."
