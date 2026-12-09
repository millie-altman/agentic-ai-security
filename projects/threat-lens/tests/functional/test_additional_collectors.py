"""Mocked contracts for NVD, FIRST EPSS, and feed collection."""

from datetime import datetime, timezone

import httpx
import pytest
import respx

from src.collectors.epss_collector import BATCH_SIZE, EPSSCollector
from src.collectors.nvd_collector import NVDCollector
from src.collectors.rss_collector import RSSCollector

NOW = datetime(2026, 12, 8, 20, tzinfo=timezone.utc)
CVE = "CVE-2026-1234"


def nvd_item(cve=CVE, **metrics):
    return {"cve": {
        "id": cve,
        "published": "2026-12-08T12:00:00",
        "descriptions": [{"lang": "en", "value": "Example NVD description."}],
        "metrics": metrics,
    }}


def rss_item(link, date="Tue, 08 Dec 2026 12:00:00 GMT", title="Vendor bulletin"):
    return (
        f"<item><title>{title}</title><link>{link}</link><pubDate>{date}</pubDate>"
        "<description>Patch guidance</description></item>"
    )


@pytest.mark.parametrize("key", [None, "synthetic-key"])
def test_nvd_optional_key_and_cvss(monkeypatch, key):
    monkeypatch.setattr("src.collectors.nvd_collector.dotenv_values", lambda *a, **k: {})
    if key is None:
        monkeypatch.delenv("NVD_API_KEY", raising=False)
    else:
        monkeypatch.setenv("NVD_API_KEY", key)
    collector = NVDCollector()
    metric = {"type": "Primary", "cvssData": {"version": "3.1", "baseScore": 7.5, "baseSeverity": "HIGH"}}
    secondary = {"type": "Secondary", "cvssData": {"version": "3.1", "baseScore": 4.0, "baseSeverity": "MEDIUM"}}
    version_two = {"baseSeverity": "LOW", "cvssData": {"version": "2.0", "baseScore": 2.0}}
    with respx.mock as router:
        route = router.get(collector.url).respond(json={"vulnerabilities": [
            nvd_item(cvssMetricV31=[secondary, metric]),
            nvd_item("CVE-2026-1235", cvssMetricV2=[version_two]),
            nvd_item("CVE-2026-1236"),
        ]})
        records = collector.collect(NOW)
    request = route.calls.last.request
    assert request.headers.get("apikey") == key
    assert "apikey" not in request.url.params
    assert request.url.params["resultsPerPage"] == "250"
    assert collector.request_interval == (0.65 if key else 6.1)
    assert records[0].severity == "high" and records[0].cvss_score == 7.5
    assert records[0].source.article_url.path.endswith(CVE)
    assert records[0].source.source_published_at.utcoffset().total_seconds() == 0
    assert records[1].severity == "low"
    assert records[2].cvss_score is None and records[2].kev_listed is None


def test_nvd_reads_local_env_only_when_process_key_is_missing(monkeypatch):
    monkeypatch.delenv("NVD_API_KEY", raising=False)
    monkeypatch.setattr("src.collectors.nvd_collector.dotenv_values", lambda *a, **k: {"NVD_API_KEY": "file-key"})
    collector = NVDCollector()
    with respx.mock as router:
        route = router.get(collector.url).respond(json={"vulnerabilities": []})
        assert collector.collect(NOW) == []
    assert route.calls.last.request.headers["apikey"] == "file-key"


def test_epss_batches_cves_and_preserves_zero_scores():
    collector = EPSSCollector()
    identifiers = {f"CVE-2026-{number:04d}" for number in range(1, BATCH_SIZE + 2)}

    def reply(request):
        assert "apikey" not in request.headers
        batch = request.url.params["cve"].split(",")
        assert len(batch) <= BATCH_SIZE
        cve = batch[0]
        return httpx.Response(200, json={"status": "OK", "data": [{
            "cve": cve, "epss": "0.00000", "percentile": "0.42", "date": "2026-12-08",
        }]})

    with respx.mock as router:
        route = router.get(collector.url).mock(side_effect=reply)
        scores = collector.collect(identifiers)
    assert route.call_count == 2 and len(scores) == 2
    assert set(scores) <= identifiers
    assert all(score.probability == 0 and score.percentile == 0.42 for score in scores.values())


@pytest.mark.parametrize("source,kind", [("cisa_advisories", "security_advisory"), ("talos_news", "news")])
def test_recent_feeds_keep_only_dated_items_with_authorized_links(source, kind):
    collector = RSSCollector(source)
    entries = (
        rss_item("/advisory")
        + rss_item("https://example.org/foreign")
        + rss_item("/old", "Tue, 01 Dec 2020 12:00:00 GMT")
        + "<item><title>Missing link and date</title></item>"
    )
    body = f'<rss version="2.0"><channel><title>Test feed</title>{entries}</channel></rss>'
    with respx.mock as router:
        route = router.get(collector.url).respond(
            content=body.encode(), headers={"Content-Type": "application/rss+xml; charset=utf-8"},
        )
        records = collector.collect(NOW)
    assert route.call_count == 1
    assert len(records) == 1
    assert records[0].intelligence_type == kind
    assert records[0].source.article_url.path == "/advisory"


def test_atom_updated_timestamp():
    collector = RSSCollector("talos_news")
    body = b'''<feed xmlns="http://www.w3.org/2005/Atom"><title>Test</title>
        <entry><title>Update</title><id>test</id><updated>2026-12-08T12:00:00Z</updated>
        <link href="https://blog.talosintelligence.com/update"/></entry></feed>'''
    with respx.mock as router:
        router.get(collector.url).respond(content=body, headers={"Content-Type": "application/atom+xml"})
        records = collector.collect(NOW)
    assert records[0].description == "Summary unavailable."
