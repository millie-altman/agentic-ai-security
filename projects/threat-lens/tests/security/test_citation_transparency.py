"""Verify preservation, source checks and content-bound article approvals."""

import hashlib
from datetime import datetime, timezone
from uuid import UUID, uuid4

import pytest

from src.citations import review_citations

pytestmark = pytest.mark.anyio


async def make_article(w):
    w.records[0].source.source_published_at = datetime(2026, 12, 8, 12, tzinfo=timezone.utc)
    w.records[0].source.collected_at = datetime(2026, 12, 8, 20, tzinfo=timezone.utc)
    latest = w.storage.save_intelligence(w.records)
    w.route.respond(json=w.response({
        "summary": {"text": "Review the vendor remediation.", "citations": ["S1"]},
        "findings": [{"category": "uncertainties", "text": "Deployment exposure is unknown.", "citations": []}],
    }))
    research = await w.client.post("/research", json={**w.payload, "snapshot": latest.name})
    assert research.status_code == 201, research.text
    w.route.respond(json=w.response({
        "title": "Defensive brief", "markdown": "Review vendor guidance [S1].", "citations": ["S1"],
    }))
    result = await w.client.post("/writing", json={
        "research_id": research.json()["research_id"], "format": "technical_brief", "request_id": str(uuid4()),
    })
    assert result.status_code == 201, result.text
    draft = result.json()
    detail = (await w.client.get("/review/" + draft["draft_id"])).json()
    return draft, detail


def decision(detail):
    return {"draft_id": detail["draft"]["draft_id"], "sha256": detail["sha256"], "decision": "approve"}


@pytest.mark.parametrize("markdown", [
    "An invented claim [S99].",
    "See [S1]. <script>test</script>",
    "See [S1]. ![tracking](https://example.test/pixel)",
    "See [S1]. [unverified](https://example.test/)",
    "An invented claim [s99].",
    "See [S1].\n\n[S1]: <javascript:alert(1)>",
    "See [S1].\n\n[S1]: <https://www.cisa.gov/unknown>",
    "See [S1].\n\n[S1 ]: <https://www.cisa.gov/unknown>",
    "See [S1].\n\n[S1\n]: <https://www.cisa.gov/unknown>",
    "See [S1](https://example.test/).",
    "See [S1][S2].",
    "See [S1].\n\n## References\n\nProse hidden in the reference section.",
    "## References\n\nNo verified sources cited.",
    "x" * 13990,
])
async def test_manual_revision_rejects_fabricated_references_without_ai(research_workspace, markdown):
    w = research_workspace
    draft, _ = await make_article(w)
    result = await w.client.post("/drafts/manual", json={"draft_id": draft["draft_id"], "markdown": markdown})
    assert result.status_code == 422, result.text
    assert w.route.call_count == 2


async def test_missing_references_block_approval_until_repaired(research_workspace):
    w = research_workspace
    draft, _ = await make_article(w)
    original = w.storage.load_draft(UUID(draft["draft_id"]))
    legacy = original.model_copy(update={"draft_id": uuid4(), "markdown": "# Legacy\n\nA forecast without evidence.\n\nReview [S1]."})
    w.storage.save_draft(legacy)
    detail = (await w.client.get(f"/review/{legacy.draft_id}")).json()
    assert not detail["citations"]["valid"]
    assert any("Missing reference definitions" in issue for issue in detail["citations"]["issues"])
    assert any("no inline citation" in issue for issue in detail["citations"]["issues"])
    assert (await w.client.post("/review/decision", json=decision(detail))).status_code == 409
    repaired = await w.client.post("/drafts/manual", json={
        "draft_id": str(legacy.draft_id), "markdown": legacy.markdown,
    })
    assert repaired.status_code == 201
    current = (await w.client.get("/review/" + repaired.json()["draft_id"])).json()
    assert current["citations"]["valid"] and current["sha256"] != detail["sha256"]
    assert (await w.client.post("/review/decision", json=decision(current))).status_code == 200
    assert w.route.call_count == 2


async def test_reference_only_revision_and_verified_publication(research_workspace):
    w = research_workspace
    draft, detail = await make_article(w)
    first = detail["evidence"][0]
    assert first["source_name"] == "CISA KEV"
    assert first["published_at"] == "2026-12-08T12:00:00Z" and first["retrieved_at"] == "2026-12-08T20:00:00Z"
    assert first["url"] == first["source_url"]
    assert detail["uncertainties"][0]["text"] == "Deployment exposure is unknown."
    assert detail["citations"] == {"valid": True, "needs_references": False, "issues": [], "used": ["S1"]}
    assert (await w.client.post("/review/decision", json=decision(detail))).status_code == 200

    s2 = detail["evidence"][1]
    markdown = draft["markdown"] + f'[S2]: <{s2["url"]}>\n'
    edited = (await w.client.post("/drafts/manual", json={"draft_id": draft["draft_id"], "markdown": markdown})).json()
    current = (await w.client.get("/review/" + edited["draft_id"])).json()
    assert current["review"]["status"] == "draft" and current["sha256"] != detail["sha256"]
    assert (await w.client.post("/review/decision", json={**decision(current), "sha256": detail["sha256"]})).status_code == 409
    for body, citations, expected in [
        ("A revised statement [S2].", ["S2"], 502),
        ("Revised claim for CVE-2026-1234 [S1].", ["S1"], 201),
    ]:
        w.route.respond(json=w.response({"title": "Updated brief", "markdown": body, "citations": citations}))
        revised = await w.client.post("/writing/edit", json={
            "draft_id": edited["draft_id"], "request_id": str(uuid4()), "markdown": edited["markdown"],
            "feedback": f"Clarify the claim in attempt {expected}.",
        })
        assert revised.status_code == expected, revised.text
    current = (await w.client.get("/review/" + revised.json()["draft_id"])).json()
    content = current["draft"]["markdown"].encode()
    assert b"## References" in content and b"[S1]:" in content and b"[S2]:" in content
    assert hashlib.sha256(content).hexdigest() == current["sha256"]
    assert (await w.client.post("/review/decision", json=decision(current))).status_code == 200
    confirmation = {"draft_id": current["draft"]["draft_id"], "sha256": current["sha256"], "confirmed": True}
    assert (await w.client.post("/review/publish", json=confirmation)).status_code == 200
    published = w.storage.data_directory / "articles" / "published" / f'{current["article_id"]}.md'
    assert content == published.read_bytes()

    research = w.storage.load_research(UUID(draft["research_id"]))
    issues = review_citations("# Claim\n\nCVE-2026-9876 [S1].", research)["issues"]
    assert any("absent from its cited evidence" in issue for issue in issues)
    assert any("No collected evidence supports" in issue for issue in issues)


async def test_removing_all_inline_markers_keeps_references_but_blocks_approval(research_workspace):
    w = research_workspace
    draft, _ = await make_article(w)
    edited = await w.client.post("/drafts/manual", json={
        "draft_id": draft["draft_id"], "markdown": "# Manual draft\n\nClaims remain for review.",
    })
    assert edited.status_code == 201
    assert "[S1]: <https://" in edited.json()["markdown"]
    detail = (await w.client.get("/review/" + edited.json()["draft_id"])).json()
    assert "Add at least one verified inline citation before approval." in detail["citations"]["issues"]
    assert (await w.client.post("/review/decision", json=decision(detail))).status_code == 409
    assert w.route.call_count == 2


async def test_legacy_active_markdown_cannot_be_approved(research_workspace):
    w = research_workspace
    draft, _ = await make_article(w)
    original = w.storage.load_draft(UUID(draft["draft_id"]))
    legacy = original.model_copy(update={
        "draft_id": uuid4(),
        "markdown": original.markdown.replace("Review vendor guidance", "<img src=https://example.test/> Review vendor guidance"),
    })
    w.storage.save_draft(legacy)
    detail = (await w.client.get(f"/review/{legacy.draft_id}")).json()
    assert not detail["citations"]["valid"]
    assert (await w.client.post("/review/decision", json=decision(detail))).status_code == 409
    assert w.route.call_count == 2
