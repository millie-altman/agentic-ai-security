"""Dashboard API contract and snapshot failure behavior."""

from hashlib import sha256
from itertools import count

import httpx
import pytest

from src.api import create_app
from src.schemas.intelligence import IntelligenceRecord, RansomwareAssociation
from src.storage import JSONStorage


pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def workspace(tmp_path, monkeypatch):
    storage = JSONStorage(tmp_path)
    sequence = count()
    monkeypatch.setattr(
        storage,
        "_generate_filename",
        lambda prefix: f"{prefix}_20261208T120000{next(sequence):06d}Z_{'0' * 32}.json",
    )
    transport = httpx.ASGITransport(app=create_app(tmp_path))
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
        yield storage, client


async def test_health_and_host_validation(workspace):
    _, client = workspace
    assert (await client.get("/health")).json() == {"status": "ok"}
    assert (await client.get("/intelligence", headers={"host": "example.org"})).status_code == 400
    assert (await client.post("/intelligence")).status_code == 405


async def test_no_snapshot(workspace):
    storage, client = workspace
    (storage.processed_directory / "intelligence_unrelated.json").write_text("{}")
    assert (await client.get("/intelligence")).json() == {
        "snapshot": None, "collected_at": None, "total": 0,
        "known_ransomware": 0, "matched": 0, "sources": {}, "records": [],
    }


async def test_empty_snapshot_remains_distinguishable(workspace):
    storage, client = workspace
    snapshot = storage.save_intelligence([])
    data = (await client.get("/intelligence")).json()
    assert data["snapshot"] == snapshot.name
    assert data["records"] == []


async def test_latest_snapshot_search_and_pagination(workspace):
    storage, client = workspace
    older = IntelligenceRecord(
        intelligence_type="vulnerability",
        title="Older vulnerability",
        description="Synthetic fixture.",
        cve_id="CVE-2026-1234",
        vendor="Example",
        date_added="2026-01-01",
        source={
            "source_id": "cisa_kev", "source_name": "CISA KEV",
            "source_url": "https://www.cisa.gov/", "collected_at": "2026-02-01T12:00:00Z",
        },
    )
    newer = older.model_copy(update={
        "title": "Newer vulnerability", "cve_id": "CVE-2026-1235",
        "date_added": older.date_added.replace(month=2),
        "ransomware_association": RansomwareAssociation.KNOWN,
    })
    storage.save_intelligence([older])
    latest = storage.save_intelligence([older, newer])

    data = (await client.get("/intelligence", params={"q": " EXAMPLE ", "limit": 1})).json()
    assert data["snapshot"] == latest.name
    assert data["total"] == data["matched"] == 2
    assert data["known_ransomware"] == 1
    assert data["collected_at"] == "2026-02-01T12:00:00Z"
    assert [record["cve_id"] for record in data["records"]] == ["CVE-2026-1235"]
    second = (await client.get("/intelligence?limit=1&offset=1")).json()
    assert [record["cve_id"] for record in second["records"]] == ["CVE-2026-1234"]
    assert (await client.get("/intelligence?q=unmatched")).json()["matched"] == 0
    assert (await client.get("/intelligence?source=nvd")).json()["matched"] == 0
    filtered = (await client.get("/intelligence?source=cisa_kev&q=synthetic")).json()
    assert filtered["matched"] == 2
    assert filtered["sources"] == {"cisa_kev": "CISA KEV"}


@pytest.mark.parametrize("params", ["limit=0", "limit=101", "offset=-1", "offset=1000001", "q=" + "a" * 101])
async def test_query_bounds(workspace, params):
    _, client = workspace
    assert (await client.get("/intelligence?" + params)).status_code == 422


@pytest.mark.parametrize("failure", ["tampered", "missing_checksum", "invalid_schema"])
@pytest.mark.parametrize("has_fallback", [True, False])
async def test_invalid_snapshot_is_never_served(workspace, failure, has_fallback):
    storage, client = workspace
    older = storage.save_intelligence([]) if has_fallback else None
    latest = storage.save_intelligence([])
    sidecar = latest.with_suffix(".sha256")
    if failure == "tampered":
        latest.write_text("private local content")
    elif failure == "invalid_schema":
        latest.write_bytes(b"[{}]")
        sidecar.write_text(sha256(latest.read_bytes()).hexdigest())
    else:
        sidecar.unlink()

    files = {path: path.read_bytes() for path in storage.processed_directory.iterdir()}
    response = await client.get("/intelligence")
    if older:
        assert response.status_code == 200
        assert response.json()["snapshot"] == older.name
    else:
        assert response.status_code == 503
        assert response.json() == {"detail": "No intelligence snapshot could be verified."}
    assert {path: path.read_bytes() for path in storage.processed_directory.iterdir()} == files


@pytest.mark.parametrize("redirect", ["directory", "snapshot", "checksum"])
async def test_redirected_snapshot_paths_are_rejected(workspace, monkeypatch, redirect):
    storage, client = workspace
    snapshot = storage.save_intelligence([])
    resolve = type(snapshot).resolve
    is_symlink = type(snapshot).is_symlink

    def resolve_path(path):
        if (redirect == "directory" and path == storage.processed_directory) or (
            redirect == "snapshot" and path == snapshot
        ):
            return storage.data_directory / "redirected"
        return resolve(path)

    def check_symlink(path):
        return (redirect == "checksum" and path == snapshot.with_suffix(".sha256")) or is_symlink(path)

    monkeypatch.setattr(type(snapshot), "resolve", resolve_path)
    monkeypatch.setattr(type(snapshot), "is_symlink", check_symlink)

    assert (await client.get("/intelligence")).status_code == 503
