"""Verify that malformed, unauthorized, and unavailable sources fail closed."""

from datetime import datetime, timezone

import httpx
import pytest
import respx

from src.collectors import http
from src.collectors.epss_collector import EPSSCollector
from src.collectors.http import CollectionError, ResponseValidationError
from src.collectors.nvd_collector import NVDCollector
from src.collectors.rss_collector import RSSCollector
from src.config_loader import ConfigurationError, SecurityValidationError

NOW = datetime(2026, 12, 8, 20, tzinfo=timezone.utc)


def test_nvd_rejects_unsafe_key_without_making_request(monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", "key\r\nunsafe")
    collector = NVDCollector()
    with respx.mock, pytest.raises(ConfigurationError, match="Invalid NVD key format"):
        collector.collect(NOW)


def test_nvd_rejects_unreadable_local_key_configuration(monkeypatch):
    monkeypatch.delenv("NVD_API_KEY", raising=False)

    def unreadable(*args, **kwargs):
        raise OSError("Sensitive path")

    monkeypatch.setattr("src.collectors.nvd_collector.dotenv_values", unreadable)
    with respx.mock, pytest.raises(ConfigurationError, match="Unable to read the NVD key configuration"):
        NVDCollector().collect(NOW)


def test_nvd_key_never_follows_a_redirect_or_alternate_configured_host(monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", "synthetic-key")
    collector = NVDCollector()
    with respx.mock as router:
        router.get(collector.url).respond(302, headers={"Location": "https://example.org/"})
        destination = router.get("https://example.org/").respond(200)
        with pytest.raises(CollectionError, match="302"):
            collector.collect(NOW)
        assert not destination.called
    collector.url = "https://example.org/"
    collector.source["allowed_hosts"] = ["example.org"]
    with pytest.raises(SecurityValidationError):
        collector.collect(NOW)


@pytest.mark.parametrize("retry_after", ["2", "120", "unexpected", None])
def test_nvd_rate_limit_and_timeout_have_bounded_retries(monkeypatch, retry_after):
    monkeypatch.setenv("NVD_API_KEY", "")
    collector = NVDCollector()
    collector.max_retries = 1
    now = [20.0]
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(http.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(http.time, "sleep", sleep)
    with respx.mock as router:
        response = (
            httpx.ReadTimeout("sensitive error") if retry_after is None else
            httpx.Response(429, headers={"Retry-After": retry_after})
        )
        route = router.get(collector.url).mock(side_effect=[response, httpx.Response(200, json={"vulnerabilities": []})])
        if retry_after in ("120", "unexpected"):
            with pytest.raises(CollectionError, match="retry budget"):
                collector.collect(NOW)
            assert route.call_count == 1
        else:
            assert collector.collect(NOW) == []
            assert route.call_count == 2
            assert sum(sleeps) >= 6.1 - 1e-8


def test_nvd_rejects_invalid_response(monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", "")
    collector = NVDCollector()
    with respx.mock as router:
        route = router.get(collector.url).respond(json={"vulnerabilities": [{"cve": {"id": "bad"}}]})
        with pytest.raises(ResponseValidationError):
            collector.collect(NOW)
    assert route.call_count == 1


@pytest.mark.parametrize("body", [
    {"status": "ERROR", "data": []},
    {"status": "OK", "data": [{"cve": "CVE-2026-4321", "epss": "0.1", "percentile": "0.5", "date": "2026-12-08"}]},
    {"status": "OK", "data": [{"cve": "CVE-2026-1234", "epss": "1.1", "percentile": "0.5", "date": "2026-12-08"}]},
])
def test_epss_rejects_invalid_or_unrequested_scores(body):
    collector = EPSSCollector()
    with respx.mock as router:
        router.get(collector.url).respond(json=body)
        with pytest.raises(ResponseValidationError):
            collector.collect({"CVE-2026-1234"})
    with pytest.raises(ResponseValidationError):
        collector.collect({"CVE-2026-1234&other=secret"})


@pytest.mark.parametrize("xml", [
    b"<rss",
    b"<!DOCTYPE rss><rss/>",
    b"<html/>",
    b"<rss/>",
])
def test_bad_feed_rejected(xml):
    collector = RSSCollector("cisa_advisories")
    with respx.mock as router:
        router.get(collector.url).respond(content=xml, headers={"Content-Type": "application/xml"})
        with pytest.raises(ResponseValidationError):
            collector.collect(NOW)
