
"""Automated tests for ThreatLens application orchestration."""

import asyncio
from datetime import datetime, timezone
from email.utils import format_datetime

import pytest
import respx
import httpx

import main as app
from src import workflow
from src import storage as storage_module
from src.config_loader import get_source
from src.api import create_app

from src.config_loader import ConfigurationError

from src.collectors.cisa_collector import CollectionError

from src.storage import (
    JSONStorage,
    StorageError,
)


@pytest.fixture
def sample_catalog():

    return {
        "title": "Synthetic CISA Catalog",
        "catalogVersion": "2026.11.25",
        "dateReleased": "2026-11-25T12:00:00Z",
        "count": 1,
        "vulnerabilities": [
            {
                "cveID": "CVE-2026-12345",
                "vendorProject": "Example Vendor",
                "product": "Example Product",
                "vulnerabilityName": "Example Vulnerability",
                "dateAdded": "2026-11-25",
                "shortDescription": "Synthetic vulnerability.",
                "requiredAction": "Apply security updates.",
                "dueDate": "2026-12-16",
                "knownRansomwareCampaignUse": "Unknown",
                "notes": "",
                "cwes": ["CWE-79"],
            }
        ],
    }


@pytest.fixture
def isolated_storage(tmp_path, monkeypatch):

    storage = JSONStorage(tmp_path / "data")

    monkeypatch.setattr(
        workflow,
        "JSONStorage",
        lambda: storage,
    )

    return storage


@pytest.fixture
def mocked_source(sample_catalog):

    with respx.mock as router:

        router.get(
            "https://www.cisa.gov/sites/default/files/"
            "feeds/known_exploited_vulnerabilities.json"
        ).mock(
            return_value=httpx.Response(
                200,
                json=sample_catalog,
            )
        )

        yield router


def test_successful_pipeline(
    isolated_storage,
    mocked_source,
):

    result = workflow.run_pipeline()

    assert result["status"] == "SUCCESS"
    assert result["records_collected"] == 1
    assert result["records_normalized"] == 1
    assert result["unique_records"] == 1
    assert result["duplicates_removed"] == 0
    assert result["records_reloaded"] == 1
    assert result["integrity_verified"] is True


def test_cli_snapshot_survives_dashboard_restart(tmp_path, monkeypatch, mocked_source):
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.setattr(storage_module, "PROJECT_ROOT", project)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(app, "run_pipeline", workflow.run_pipeline)
    assert app.main() == 0
    storage = JSONStorage()
    snapshot, = storage.processed_directory.glob("*.json")
    files = {path: path.read_bytes() for path in storage.data_directory.rglob("*") if path.is_file()}
    assert len(files) == 4

    async def get_snapshot():
        transport = httpx.ASGITransport(app=create_app())
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            return await client.get("/intelligence")

    for directory in (tmp_path, project):
        monkeypatch.chdir(directory)
        response = asyncio.run(get_snapshot())
        assert response.status_code == 200
        data = response.json()
        assert data["snapshot"] == snapshot.name
        assert data["total"] == data["matched"] == 1
        assert data["records"][0]["cve_id"] == "CVE-2026-12345"
    assert mocked_source.calls.call_count == 1
    assert {path: path.read_bytes() for path in storage.data_directory.rglob("*") if path.is_file()} == files


@pytest.mark.parametrize("failed", [None, "cisa_kev", "first_epss", "nvd"])
def test_full_collection_saves_available_sources_with_enrichment(
    isolated_storage, mocked_source, sample_catalog, monkeypatch, failed,
):
    monkeypatch.setenv("NVD_API_KEY", "")
    monkeypatch.setattr(workflow, "load_sources", lambda: {
        source: get_source(source) for source in ("nvd", "first_epss", "cisa_advisories")
    })
    if failed == "cisa_kev":
        mocked_source.get(get_source("cisa_kev")["url"]).respond(403)
    else:
        mocked_source.get(get_source("cisa_kev")["url"]).respond(json=sample_catalog)

    nvd = mocked_source.get(get_source("nvd")["url"])
    if failed == "nvd":
        nvd.respond(403)
    else:
        nvd.respond(json={"vulnerabilities": [
            {"cve": {"id": cve, "published": "2026-12-08T12:00:00Z", "descriptions": []}}
            for cve in ("CVE-2026-12345", "CVE-2026-45678")
        ]})
    epss = mocked_source.get(get_source("first_epss")["url"])
    if failed == "first_epss":
        epss.respond(403)
    else:
        epss.respond(json={"status": "OK", "data": [
            {"cve": "CVE-2026-12345", "epss": "0.34", "percentile": "0.8", "date": "2026-12-08"}
        ]})
    published = format_datetime(datetime.now(timezone.utc), usegmt=True)
    mocked_source.get(get_source("cisa_advisories")["url"]).respond(
        content=(
            '<rss version="2.0"><channel><title>Advisories</title><item><title>New bulletin</title>'
            f'<link>https://www.cisa.gov/advisory</link><pubDate>{published}</pubDate>'
            '</item></channel></rss>'
        ).encode(),
        headers={"Content-Type": "application/rss+xml"},
    )

    summary = workflow.run_full_pipeline()
    assert summary["status"] == ("PARTIAL" if failed else "SUCCESS")
    snapshot = isolated_storage.load_collection(
        isolated_storage.processed_directory / summary["processed_snapshot"]
    )
    assert snapshot.metadata.status == summary["status"]
    assert snapshot.metadata.sources == {
        source: "unavailable" if source == failed else "collected"
        for source in ("cisa_kev", "nvd", "first_epss", "cisa_advisories")
    }
    if failed == "cisa_kev":
        assert snapshot.metadata.raw_snapshot is None
    else:
        assert snapshot.metadata.raw_snapshot == summary["raw_snapshot"]
    records = snapshot.records
    assert {record.source.source_id for record in records} == (
        {"cisa_kev", "nvd", "cisa_advisories"} - {failed}
    )
    for record in records:
        if record.cve_id == "CVE-2026-12345":
            assert record.kev_listed is (None if failed == "cisa_kev" else True)
            assert (record.epss.probability if record.epss else None) == (None if failed == "first_epss" else 0.34)
        elif record.cve_id:
            assert record.kev_listed is (None if failed == "cisa_kev" else False)
            assert record.epss is None


def test_refresh_retains_old_records_and_tracks_meaningful_changes(
    isolated_storage, mocked_source, monkeypatch, sample_catalog,
):
    monkeypatch.setenv("NVD_API_KEY", "")
    monkeypatch.setattr(workflow, "load_sources", lambda: {"nvd": get_source("nvd")})
    nvd = mocked_source.get(get_source("nvd")["url"])
    nvd.respond(json={"vulnerabilities": [{"cve": {
        "id": "CVE-2020-8686", "published": "2020-10-01T00:00:00",
        "lastModified": "2026-12-08T18:00:00", "descriptions": [],
    }}]})
    first = workflow.run_full_pipeline()
    prior_path = isolated_storage.processed_directory / first["processed_snapshot"]
    prior_bytes = prior_path.read_bytes()
    assert first["changes"] == {"baseline": None, "added": 2, "updated": 0}

    sample_catalog["catalogVersion"] = "2026.11.26"
    sample_catalog["vulnerabilities"][0]["requiredAction"] = "Install the updated fix."
    new = {**sample_catalog["vulnerabilities"][0], "cveID": "CVE-2026-12346"}
    sample_catalog["vulnerabilities"].append(new)
    sample_catalog["count"] = 2
    mocked_source.get(get_source("cisa_kev")["url"]).respond(json=sample_catalog)
    nvd.respond(403)
    second = workflow.run_full_pipeline()
    assert second["status"] == "PARTIAL" and second["sources"]["nvd"] == "unavailable"
    assert second["changes"] == {"baseline": first["processed_snapshot"], "added": 1, "updated": 1}
    assert second["unique_records"] == 3 and prior_path.read_bytes() == prior_bytes
    current = isolated_storage.load_intelligence(isolated_storage.processed_directory / second["processed_snapshot"])
    assert "CVE-2020-8686" in {row.cve_id for row in current}

    sample_catalog["catalogVersion"] = "2026.11.27"
    mocked_source.get(get_source("cisa_kev")["url"]).respond(json=sample_catalog)
    third = workflow.run_full_pipeline()
    assert third["changes"] == {"baseline": second["processed_snapshot"], "added": 0, "updated": 0}


def test_bounded_nvd_refresh_reports_partial_and_keeps_valid_records(
    isolated_storage, mocked_source, monkeypatch,
):
    monkeypatch.setenv("NVD_API_KEY", "")
    monkeypatch.setattr(workflow, "load_sources", lambda: {"nvd": get_source("nvd")})
    monkeypatch.setattr("src.collectors.nvd_collector.PAGE_SIZE", 1)
    monkeypatch.setattr("src.collectors.nvd_collector.MAX_PAGES", 1)
    mocked_source.get(get_source("nvd")["url"]).respond(json={"totalResults": 2, "vulnerabilities": [{"cve": {
        "id": "CVE-2020-8686", "published": "2020-10-01T00:00:00", "descriptions": [],
    }}]})
    result = workflow.run_full_pipeline()
    assert result["status"] == "PARTIAL" and result["sources"]["nvd"] == "partial"
    assert result["unique_records"] == 2


def test_full_collection_with_no_available_sources_preserves_snapshot(
    isolated_storage, mocked_source, monkeypatch,
):
    previous = isolated_storage.save_intelligence([])
    mocked_source.get(get_source("cisa_kev")["url"]).respond(403)
    monkeypatch.setattr(workflow, "load_sources", lambda: {"nvd": {"enabled": False}})
    with pytest.raises(CollectionError, match="No source returned intelligence"):
        workflow.run_full_pipeline()
    assert list(isolated_storage.processed_directory.glob("*.json")) == [previous]


def test_pipeline_creates_snapshots(
    isolated_storage,
    mocked_source,
):

    workflow.run_pipeline()

    assert len(
        list(isolated_storage.raw_directory.glob("*.json"))
    ) == 1

    assert len(
        list(isolated_storage.processed_directory.glob("*.json"))
    ) == 1

    assert len(
        list(isolated_storage.raw_directory.glob("*.sha256"))
    ) == 1

    assert len(
        list(isolated_storage.processed_directory.glob("*.sha256"))
    ) == 1


def test_pipeline_execution_duration(
    isolated_storage,
    mocked_source,
):

    result = workflow.run_pipeline()

    assert result["duration_seconds"] >= 0


def test_successful_application_exit(
    isolated_storage,
    mocked_source,
    monkeypatch,
    capsys,
):
    monkeypatch.setattr(workflow, "load_sources", lambda: {})

    assert app.main() == 0

    output = capsys.readouterr().out

    assert "THREATLENS" in output
    assert "SUCCESS" in output


def raise_error(error):

    def failing_function(*args, **kwargs):
        raise error

    return failing_function


@pytest.mark.parametrize(
    "error, expected_exit_code",
    [
        (ConfigurationError("Test"), 1),
        (CollectionError("Test"), 2),
        (StorageError("Test"), 3),
        (app.PipelineError("Test"), 4),
        (RuntimeError("Test"), 5),
        (KeyboardInterrupt(), 130),
    ],
)
def test_controlled_exit_codes(
    monkeypatch,
    error,
    expected_exit_code,
):

    monkeypatch.setattr(
        app,
        "run_pipeline",
        raise_error(error),
    )

    assert app.main() == expected_exit_code


def test_invalid_logging_level():

    with pytest.raises(ConfigurationError):

        app.configure_logging({
            "logging": {
                "level": "INVALID"
            }
        })


def test_processed_integrity_failure(
    isolated_storage,
    mocked_source,
    monkeypatch,
):

    monkeypatch.setattr(
        isolated_storage,
        "load_intelligence",
        lambda path: [],
    )

    with pytest.raises(
        app.PipelineError,
        match="Processed intelligence",
    ):

        workflow.run_pipeline()


def test_normalization_count_mismatch(
    isolated_storage,
    mocked_source,
    monkeypatch,
):

    monkeypatch.setattr(
        workflow.IntelligenceNormalizer,
        "normalize_cisa_catalog",
        lambda self, catalog, collected_at=None: [],
    )

    with pytest.raises(
        app.PipelineError,
        match="Normalization record count",
    ):

        workflow.run_pipeline()
