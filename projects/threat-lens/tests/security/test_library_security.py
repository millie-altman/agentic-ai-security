"""Library downloads and restores require verified, contained files."""

import base64
import hashlib
import json
from datetime import datetime, timezone

import httpx
import pytest

from src import library
from src.api import create_app
from src.schemas.intelligence import CollectionMetadata

pytestmark = pytest.mark.anyio


@pytest.mark.parametrize("issue", ["tampered", "orphan", "redirected"])
async def test_corrupt_library_entries_are_visible_but_unreadable(research_workspace, monkeypatch, issue):
    workspace = research_workspace
    if issue == "tampered":
        workspace.snapshot.write_bytes(b"[]")
    elif issue == "orphan":
        workspace.snapshot.unlink()
    else:
        sidecar = workspace.snapshot.with_suffix(".sha256")
        is_symlink = type(sidecar).is_symlink
        monkeypatch.setattr(type(sidecar), "is_symlink", lambda path: path == sidecar or is_symlink(path))
    entries = (await workspace.client.get("/library")).json()["entries"]
    assert [(row["id"], row["integrity"]) for row in entries] == [(workspace.snapshot.name, "failed")]
    path = f"/library/processed/{workspace.snapshot.name}"
    assert (await workspace.client.get(path)).status_code == 404
    assert (await workspace.client.get(path + "/download")).status_code == 404
    assert (await workspace.client.get("/library/backup")).status_code == 409
    assert not workspace.route.called


@pytest.mark.parametrize("issue", ["duplicate", "unsafe_path", "bad_checksum", "invalid_base64", "schema", "conflict", "source_link"])
async def test_invalid_backup_cannot_change_local_storage(research_workspace, tmp_path, issue):
    workspace = research_workspace
    workspace.storage.save_intelligence(workspace.records)
    backup = (await workspace.client.get("/library/backup")).json()
    entries = backup["entries"]
    modified = entries[-1]
    if issue == "duplicate":
        entries.append(modified)
    elif issue == "unsafe_path":
        modified["name"] = "../private.json"
    elif issue == "bad_checksum":
        modified["sha256"] = "0" * 64
    elif issue == "invalid_base64":
        modified["content"] = "+"
    elif issue == "schema":
        payload = b'{"private":"invalid snapshot"}'
        modified.update(content=base64.b64encode(payload).decode(), sha256=hashlib.sha256(payload).hexdigest())
    elif issue == "source_link":
        records = json.loads(base64.b64decode(modified["content"]))
        records[0]["source"]["article_url"] = "https://unapproved.example/advisory"
        payload = json.dumps(records).encode()
        modified.update(content=base64.b64encode(payload).decode(), sha256=hashlib.sha256(payload).hexdigest())

    if issue == "conflict":
        payload = b"[]"
        modified.update(content=base64.b64encode(payload).decode(), sha256=hashlib.sha256(payload).hexdigest())
        result = await workspace.client.post("/library/restore", json=backup)
        assert result.status_code == 409
        assert workspace.storage.load_intelligence(workspace.snapshot) == workspace.records
    else:
        target = tmp_path / "restore"
        transport = httpx.ASGITransport(app=create_app(target))
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            assert (await client.post("/library/restore", json=backup, headers={"x-threatlens-research": "1"})).status_code == 409
        assert not list(target.rglob("*.json"))
    assert not workspace.route.called


async def test_backup_limits_and_redirected_paths(research_workspace, monkeypatch):
    workspace = research_workspace
    client = workspace.client
    monkeypatch.setattr(library, "MAX_BACKUP_BYTES", 1)
    assert (await client.get("/library/backup")).status_code == 409
    assert (await client.get("/library/invalid/nothing")).status_code == 422
    assert (await client.get("/library/processed/%2E%2E%5Cprivate.json/download")).status_code == 404
    directory = workspace.storage.processed_directory
    resolve = type(directory).resolve
    monkeypatch.setattr(type(directory), "resolve", lambda path: directory.parent if path == directory else resolve(path))
    assert (await client.get("/library")).status_code == 503
    assert not workspace.route.called


async def test_status_metadata_is_searchable(research_workspace):
    workspace = research_workspace
    collection = workspace.storage.save_intelligence(workspace.records, CollectionMetadata(
        collected_at=datetime(2030, 1, 1, tzinfo=timezone.utc), status="PARTIAL",
        sources={"cisa_kev": "collected", "example_rss": "unavailable"}, raw_snapshot=None,
    ))
    response = await workspace.client.get("/library", params={"source": "example_rss", "day": "2030-01-01"})
    assert response.json()["entries"][0]["collection_status"] == "PARTIAL"
    detail = await workspace.client.get(f"/library/processed/{collection.name}")
    assert detail.json()["content"]["metadata"]["sources"]["example_rss"] == "unavailable"
    assert not workspace.route.called


async def test_restore_retries_after_file_creation_failure(research_workspace, tmp_path, monkeypatch):
    workspace = research_workspace
    backup = (await workspace.client.get("/library/backup")).json()
    destination = tmp_path / "new_library"
    transport = httpx.ASGITransport(app=create_app(destination))
    link = library.os.link

    def fail_json_link(source, target):
        if target.suffix == ".json":
            raise OSError("Synthetic file creation failure")
        return link(source, target)

    async with httpx.AsyncClient(transport=transport, base_url="http://localhost",
                                 headers={"x-threatlens-research": "1"}) as client:
        with monkeypatch.context() as patch:
            patch.setattr(library.os, "link", fail_json_link)
            assert (await client.post("/library/restore", json=backup)).status_code == 409
        assert list((destination / "processed").iterdir()) == []
        assert (await client.post("/library/restore", json=backup)).json()["restored"] == 1
    assert not workspace.route.called


@pytest.mark.parametrize("url", ["https://unapproved.example/article", "https://www.cisa.gov/>\n<script>"])
async def test_restore_rejects_untrusted_research_links(research_workspace, tmp_path, url):
    workspace = research_workspace
    response = await workspace.client.post("/research", json=workspace.payload)
    assert response.status_code == 201
    backup = (await workspace.client.get("/library/backup")).json()
    entry = next(entry for entry in backup["entries"] if entry["category"] == "research")
    research = json.loads(base64.b64decode(entry["content"]))
    research["evidence"][0]["url"] = url
    payload = json.dumps(research).encode()
    entry.update(content=base64.b64encode(payload).decode(), sha256=hashlib.sha256(payload).hexdigest())
    destination = tmp_path / "safe_library"
    transport = httpx.ASGITransport(app=create_app(destination))
    async with httpx.AsyncClient(transport=transport, base_url="http://localhost",
                                 headers={"x-threatlens-research": "1"}) as client:
        assert (await client.post("/library/restore", json=backup)).status_code == 409
    assert not list(destination.rglob("*.json"))
    assert workspace.route.call_count == 1
