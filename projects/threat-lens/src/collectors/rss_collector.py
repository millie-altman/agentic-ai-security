"""Collect recent items from explicitly enabled RSS and Atom feeds."""

from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin
from uuid import NAMESPACE_URL, uuid5

import feedparser
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

from src.collectors.http import HTTPCollector, ResponseValidationError
from src.config_loader import SecurityValidationError, get_source, load_settings, validate_source_url
from src.schemas.intelligence import IntelligenceRecord, IntelligenceType, SourceMetadata


class RSSCollector(HTTPCollector):
    content_types = ("application/rss+xml", "application/atom+xml", "application/xml", "text/xml")

    def __init__(self, source_id: str):
        self.source_id = source_id
        super().__init__(get_source(source_id), load_settings())
        self.max_response_size = min(self.max_response_size, 2 * 1024 * 1024)

    def collect(self, now: datetime) -> list[IntelligenceRecord]:
        data = self.fetch()
        try:
            root = ElementTree.fromstring(data, forbid_dtd=True, forbid_entities=True, forbid_external=True)
        except (ElementTree.ParseError, DefusedXmlException, ValueError, LookupError):
            raise ResponseValidationError("Invalid RSS or Atom XML.") from None
        if root.tag not in {"rss", "{http://www.w3.org/2005/Atom}feed", "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}RDF"}:
            raise ResponseValidationError("Unexpected RSS or Atom root.")
        if root.tag == "rss" and root.find("channel") is None:
            raise ResponseValidationError("Missing RSS channel.")
        try:
            feed = feedparser.parse(data, resolve_relative_uris=False, sanitize_html=True)
        except (ValueError, LookupError, RecursionError):
            raise ResponseValidationError("Invalid RSS or Atom feed.") from None
        if feed.bozo:
            raise ResponseValidationError("Invalid RSS or Atom feed.")

        recent = []
        for item in feed.entries:
            entry = self.normalize(item, now)
            if entry is not None:
                recent.append(entry)
        recent.sort(key=lambda record: record.source.source_updated_at or record.source.source_published_at, reverse=True)
        return recent[:40]

    def normalize(self, item: dict, now: datetime) -> IntelligenceRecord | None:
        modified = item["updated_parsed"] if "updated_parsed" in item else None
        timestamp = item.get("published_parsed") or modified
        title = item.get("title", "").strip()
        link = item.get("link")
        if not timestamp or not title or not link:
            return None
        try:
            published = datetime(*timestamp[:6], tzinfo=timezone.utc)
            updated = datetime(*modified[:6], tzinfo=timezone.utc) if modified else None
            if not now - timedelta(days=14) <= max(published, updated or published) <= now:
                return None
            link = urljoin(self.url, link)
            validate_source_url(link, self.source["allowed_hosts"])
            return IntelligenceRecord(
                record_id=uuid5(NAMESPACE_URL, f"threatlens:{self.source_id}:{link}"),
                intelligence_type=(
                    IntelligenceType.NEWS if self.source["category"] == "cybersecurity_news"
                    else IntelligenceType.SECURITY_ADVISORY
                ),
                title=title[:1000],
                description=(item.get("summary", "").strip() or "Summary unavailable.")[:20000],
                source=SourceMetadata(
                    source_id=self.source_id,
                    source_name=self.source["name"],
                    source_url=self.url,
                    article_url=link,
                    source_published_at=published,
                    source_updated_at=updated,
                    trust_level=self.source["trust_level"],
                    collected_at=now,
                ),
            )
        except (SecurityValidationError, ValueError):
            return None
