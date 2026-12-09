"""Human review and local publishing through the normal API."""

import hashlib
from uuid import UUID, uuid4

import anyio
import pytest

pytestmark = pytest.mark.anyio


async def create_draft(workspace, markdown="Guidance [S1]."):
    workspace.route.respond(json=workspace.response())
    research = await workspace.client.post("/research", json=workspace.payload)
    if research.status_code == 409:
        saved = (await workspace.client.get("/editorial")).json()["research"][0]
    else:
        assert research.status_code == 201
        saved = research.json()
    workspace.route.respond(json=workspace.response({
        "title": "Defensive brief", "markdown": markdown, "citations": ["S1"],
    }))
    result = await workspace.client.post("/writing", json={
        "request_id": str(uuid4()), "format": "technical_brief", "research_id": saved["research_id"],
        "instructions": str(uuid4()),
    })
    assert result.status_code == 201
    return (await workspace.client.get("/review/" + result.json()["draft_id"])).json()


def decision(detail, action="approve", feedback=""):
    return {"draft_id": detail["draft"]["draft_id"], "sha256": detail["sha256"], "decision": action, "feedback": feedback}


async def test_approval_edit_reapproval_and_publication_do_not_call_ai(research_workspace):
    workspace = research_workspace
    detail = await create_draft(workspace)
    calls = workspace.route.call_count
    old_id = detail["draft"]["draft_id"]
    article_id = detail["article_id"]
    articles = workspace.storage.data_directory / "articles"
    finished = articles / "finished" / f"{article_id}.md"
    published = articles / "published" / f"{article_id}.md"

    approved = await workspace.client.post("/review/decision", json=decision(detail, feedback="Reviewed sources."))
    assert approved.status_code == 200
    assert approved.json()["review"]["verified"]
    assert hashlib.sha256(finished.read_bytes()).hexdigest() == detail["sha256"]
    assert (await workspace.client.post("/review/decision", json=decision(detail))).status_code == 409
    assert (await workspace.client.post("/drafts/manual", json={
        "draft_id": old_id, "markdown": detail["draft"]["markdown"],
    })).status_code == 409

    new_content = "# Revised brief\r\n\r\nReview the source [S1].\r\n\r\nA manual note.\r\n"
    changed = await workspace.client.post("/drafts/manual", json={"draft_id": old_id, "markdown": new_content})
    assert changed.status_code == 201
    final_markdown = changed.json()["markdown"].encode()
    assert b"## References\n" in final_markdown and b"[S1]: <https://" in final_markdown
    active_id = changed.json()["draft_id"]
    assert not finished.exists()
    assert (await workspace.client.get("/review/" + old_id)).json()["review"]["status"] == "superseded"
    current = (await workspace.client.get("/review/" + active_id)).json()
    assert current["review"]["status"] == "draft"
    assert [entry["event"] for entry in current["history"]] == ["approved", "manual_revision"]
    assert [item["draft_id"] for item in current["revisions"]] == [old_id, active_id]
    assert (await workspace.client.post("/review/decision", json={**decision(current), "sha256": detail["sha256"]})).status_code == 409
    assert (await workspace.client.post("/review/decision", json=decision(current))).status_code == 200
    assert finished.read_bytes() == final_markdown

    confirmation = {
        "draft_id": active_id, "sha256": current["sha256"], "confirmed": True,
        "published_url": "https://example.org/my-article", "published_date": "2026-12-08",
    }
    result = await workspace.client.post("/review/publish", json=confirmation)
    assert result.status_code == 200
    assert result.json()["review"]["published_url"] == confirmation["published_url"]
    assert result.json()["review"]["published_date"] == confirmation["published_date"]
    assert published.read_bytes() == final_markdown
    assert not finished.exists()
    assert (await workspace.client.post("/review/publish", json=confirmation)).status_code == 409
    assert (await workspace.client.get("/review")).json()["articles"][0]["status"] == "published"
    assert (await workspace.client.post("/drafts/manual", json={"draft_id": active_id, "markdown": "# Updated"})).status_code == 409
    assert (await workspace.client.post("/writing/edit", json={
        "request_id": str(uuid4()), "draft_id": active_id, "markdown": new_content, "feedback": "Edit",
    })).status_code == 409
    assert workspace.route.call_count == calls


async def test_untracked_destinations_and_failed_publication_preserve_approved_file(research_workspace, monkeypatch):
    workspace = research_workspace
    detail = await create_draft(workspace)
    root = workspace.storage.data_directory / "articles"
    name = detail["article_id"] + ".md"
    finished = root / "finished" / name
    published = root / "published" / name
    finished.parent.mkdir()
    finished.write_bytes(b"existing")
    assert (await workspace.client.post("/review/decision", json=decision(detail))).status_code == 409
    assert finished.read_bytes() == b"existing"
    finished.unlink()
    assert (await workspace.client.post("/review/decision", json=decision(detail))).status_code == 200
    published.parent.mkdir()
    published.write_bytes(b"leave this alone")
    request = {"draft_id": detail["draft"]["draft_id"], "sha256": detail["sha256"], "confirmed": True}
    assert (await workspace.client.post("/review/publish", json=request)).status_code == 409
    assert published.read_bytes() == b"leave this alone"
    published.unlink()

    from src.review import ArticleReview

    with monkeypatch.context() as patch:
        def fail(*args, **kwargs):
            raise OSError("local file failure")
        patch.setattr(ArticleReview, "record", fail)
        assert (await workspace.client.post("/review/publish", json=request)).status_code == 503
    assert finished.read_bytes() == detail["draft"]["markdown"].encode()
    assert not published.exists()
    assert (await workspace.client.post("/review/publish", json=request)).status_code == 200
    assert (await workspace.client.get("/review/" + detail["draft"]["draft_id"])).json()["review"]["published_url"] is None


async def test_reject_records_feedback_and_ai_revision_requires_explicit_request(research_workspace):
    workspace = research_workspace
    detail = await create_draft(workspace)
    calls = workspace.route.call_count
    assert (await workspace.client.post("/review/decision", json=decision(detail))).status_code == 200
    rejected = await workspace.client.post("/review/decision", json=decision(detail, "reject", "Rework evidence."))
    assert rejected.status_code == 200
    assert rejected.json()["history"][-1]["feedback"] == "Rework evidence."
    assert not (workspace.storage.data_directory / "articles" / "finished" / f'{detail["article_id"]}.md').exists()
    assert workspace.route.call_count == calls
    workspace.route.respond(json=workspace.response({
        "title": "Revised brief", "markdown": "Updated guidance [S1].", "citations": ["S1"],
    }))
    revised = await workspace.client.post("/writing/edit", json={
        "request_id": str(uuid4()), "draft_id": detail["draft"]["draft_id"],
        "markdown": detail["draft"]["markdown"], "feedback": "Clarify the impact.",
    })
    assert revised.status_code == 201
    assert workspace.route.call_count == calls + 1
    new_review = (await workspace.client.get("/review/" + revised.json()["draft_id"])).json()
    assert new_review["review"]["status"] == "draft"
    assert new_review["history"][-1]["event"] == "ai_revision"


async def test_deduplication_confirmation_and_tamper_protection(research_workspace):
    workspace = research_workspace
    first = await create_draft(workspace)
    duplicate = await create_draft(workspace)
    calls = workspace.route.call_count
    request = {
        "draft_id": first["draft"]["draft_id"], "sha256": first["sha256"], "confirmed": True,
    }
    assert (await workspace.client.post("/review/publish", json=request)).status_code == 409
    assert (await workspace.client.post("/review/decision", json=decision(first), headers={"X-ThreatLens-Research": ""})).status_code == 403
    assert (await workspace.client.post("/review/decision", json=decision(first))).status_code == 200
    assert (await workspace.client.post("/review/decision", json=decision(duplicate))).status_code == 409
    assert (await workspace.client.post("/review/publish", json={**request, "confirmed": 1})).status_code == 422
    assert (await workspace.client.post("/review/publish", json={**request, "published_url": "https://user:pass@example.org/"})).status_code == 422
    assert (await workspace.client.post("/review/publish", json={**request, "sha256": "f" * 64})).status_code == 409
    assert (await workspace.client.get("/review/../published/file.md")).status_code == 404
    root = workspace.storage.data_directory / "articles"
    finished = root / "finished" / f'{first["article_id"]}.md'
    finished.write_text("unapproved bytes")
    assert (await workspace.client.get("/review/" + first["draft"]["draft_id"])).json()["review"]["verified"] is False
    assert (await workspace.client.post("/review/publish", json=request)).status_code == 409
    assert not (root / "published").exists()
    assert workspace.route.call_count == calls


async def test_concurrent_decisions_have_one_winner(research_workspace):
    workspace = research_workspace
    detail = await create_draft(workspace)
    calls = workspace.route.call_count
    results = []

    async def approve():
        response = await workspace.client.post("/review/decision", json=decision(detail))
        results.append(response.status_code)

    async with anyio.create_task_group() as group:
        group.start_soon(approve)
        group.start_soon(approve)
    assert sorted(results) == [200, 409]
    assert workspace.route.call_count == calls


async def test_legacy_revision_branches_cannot_bypass_active_review(research_workspace):
    from src.citations import revise_markdown

    workspace = research_workspace
    detail = await create_draft(workspace)
    parent = workspace.storage.load_draft(UUID(detail["draft"]["draft_id"]))
    research = workspace.storage.load_research(parent.research_id)
    left, right = (parent.model_copy(update={
        "draft_id": uuid4(), "previous_id": parent.draft_id,
        "markdown": revise_markdown(heading, parent.markdown, research),
    }) for heading in ("# Left\n\nGuidance [S1].", "# Right\n\nGuidance [S1]."))
    for draft in (left, right):
        workspace.storage.save_draft(draft)
    assert (await workspace.client.post("/review/decision", json=decision(detail))).status_code == 409
    child = (await workspace.client.get(f"/review/{left.draft_id}")).json()
    assert (await workspace.client.post("/review/decision", json=decision(child))).status_code == 200
    listing = (await workspace.client.get("/review")).json()["articles"]
    assert [entry["draft_id"] for entry in listing] == [str(left.draft_id)]
    sibling = (await workspace.client.get(f"/review/{right.draft_id}")).json()
    assert sibling["review"]["status"] == "superseded"
    assert (await workspace.client.post("/review/decision", json=decision(sibling))).status_code == 409

    loop_id = uuid4()
    workspace.storage.save_draft(parent.model_copy(update={"draft_id": loop_id, "previous_id": loop_id}))
    assert (await workspace.client.get(f"/review/{loop_id}")).status_code == 503


async def test_rejecting_unreviewed_draft_requires_a_revision_before_approval(research_workspace):
    workspace = research_workspace
    detail = await create_draft(workspace)
    assert (await workspace.client.get("/review")).json()["articles"][0]["status"] == "draft"
    assert (await workspace.client.post("/review/decision", json=decision(detail, "reject"))).status_code == 200
    assert (await workspace.client.post("/review/decision", json=decision(detail))).status_code == 409
    assert not (workspace.storage.data_directory / "articles" / "finished").exists()


async def test_missing_approved_file_blocks_publication_but_allows_new_draft(research_workspace):
    workspace = research_workspace
    detail = await create_draft(workspace)
    assert (await workspace.client.post("/review/decision", json=decision(detail))).status_code == 200
    file = workspace.storage.data_directory / "articles" / "finished" / f'{detail["article_id"]}.md'
    file.unlink()
    listing = (await workspace.client.get("/review")).json()["articles"]
    assert listing[0]["verified"] is False
    assert (await workspace.client.post("/drafts/manual", json={
        "draft_id": detail["draft"]["draft_id"], "markdown": "# Replacement",
    })).status_code == 201


async def test_redirected_final_directory_and_no_op_ai_revision(research_workspace, monkeypatch):
    workspace = research_workspace
    detail = await create_draft(workspace)
    root = workspace.storage.data_directory / "articles"
    resolve = type(root).resolve

    def redirect(path, *args, **kwargs):
        return root if path == root / "finished" else resolve(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(type(root), "resolve", redirect)
        assert (await workspace.client.post("/review/decision", json=decision(detail))).status_code == 503
    assert (await workspace.client.post("/review/decision", json=decision(detail))).status_code == 200
    response = await workspace.client.post("/writing/edit", json={
        "request_id": str(uuid4()), "draft_id": detail["draft"]["draft_id"],
        "markdown": detail["draft"]["markdown"], "feedback": "Review terminology.",
    })
    assert response.status_code == 409
    assert (await workspace.client.get("/review")).json()["articles"][0]["status"] == "finished"
