"""Validate article citations and build the editor-managed References section."""

import re

from src.config_loader import validate_source_url
from src.schemas.research import CVE_PATTERN, ResearchResult
from src.schemas.writing import MAX_ARTICLE_CHARS

CITATION = re.compile(r"(?<!\\)\[(S[0-9]+)\]")
CITATION_OVERRIDE = re.compile(r"\[S[0-9]+\]\s*\(|\[S[0-9]+\]\[", re.IGNORECASE)
REFERENCE_LIKE = re.compile(r"^[ \t]*\[[^\]]+\]\s*:", re.MULTILINE)
MARKER_LIKE = re.compile(r"(?<!\\)\[\s*(S[0-9]+)\s*\]", re.IGNORECASE)
DEFINITION = re.compile(r"^\s{0,3}\[(S[0-9]+)\]:[ \t]*(.*?)\s*$", re.IGNORECASE)
REFERENCE_ROW = re.compile(r"^- \[S[0-9]+\](?: — .+)?$")
ACTIVE_MARKDOWN = re.compile(r"<[a-z/!?]|!\[|\]\s*\(", re.IGNORECASE)
REFERENCE_HEADING = "## References"
NO_REFERENCES = "No verified sources cited."


class CitationError(ValueError):
    """Markdown contains a citation that cannot be verified."""


def validate_source_reference(source, cve, url, sources):
    if source == "nvd" and cve and CVE_PATTERN.fullmatch(cve) and url == f"https://nvd.nist.gov/vuln/detail/{cve}":
        return
    config = sources.get(source, {})
    validate_source_url(url, config.get("allowed_hosts", []) if isinstance(config, dict) else [])


def split_markdown(markdown, evidence):
    """Read current and legacy definitions and separate the editable body."""
    body = []
    definitions = set()
    section = False
    for line in markdown.splitlines():
        stripped = line.strip()
        if stripped.casefold() == REFERENCE_HEADING.casefold():
            if section:
                raise CitationError("Use a single References section.")
            section = True
            continue
        definition = DEFINITION.fullmatch(line)
        if definition:
            identifier, url = definition.groups()
            identifier = identifier.upper()
            item = evidence.get(identifier)
            if identifier in definitions or item is None or url not in {item.url, f"<{item.url}>"}:
                raise CitationError(f"Reference [{identifier}] does not match the saved evidence.")
            definitions.add(identifier)
        elif REFERENCE_LIKE.match(line):
            raise CitationError("Use verified citation definitions from saved research.")
        elif section:
            if stripped and stripped != NO_REFERENCES and not REFERENCE_ROW.fullmatch(stripped):
                raise CitationError("Put article text before the managed References section.")
        else:
            body.append(line)
    text = "\n".join(body).strip()
    if ACTIVE_MARKDOWN.search(text):
        raise CitationError("Remove HTML, images, and inline links. Use verified citation markers for links.")
    markers = set(CITATION.findall(text))
    if (not markers <= evidence.keys() or CITATION_OVERRIDE.search(text) or REFERENCE_LIKE.search(text)
            or any(match[0] != f"[{match[1].upper()}]" for match in MARKER_LIKE.finditer(text))):
        raise CitationError("Use inline citation markers from the saved research evidence.")
    return text, markers, definitions


def render_article(body, identifiers, evidence):
    rows = []
    definitions = []
    for identifier in sorted(identifiers, key=lambda value: (len(value), value)):
        item = evidence[identifier]
        label = re.sub(r"([\\`*_{}\[\]<>!])", r"\\\1", " ".join(item.source_name.split()) or item.source_id)
        rows.append(f"- [{identifier}] — {label}")
        definitions.append(f"[{identifier}]: <{item.url}>")
    references = "\n".join(rows) + "\n\n" + "\n".join(definitions) if rows else NO_REFERENCES
    return f"{body.strip()}\n\n{REFERENCE_HEADING}\n\n{references}\n"


def revise_markdown(markdown, previous, research: ResearchResult):
    evidence = {item.citation: item for item in research.evidence}
    body, markers, definitions = split_markdown(markdown, evidence)
    retained = set(CITATION.findall(previous)) & evidence.keys()
    if not body:
        raise CitationError("Article text is required.")
    revised = render_article(body, markers | definitions | retained, evidence)
    if len(revised) > MAX_ARTICLE_CHARS:
        raise CitationError("Shorten the article to leave room for its verified References section.")
    return revised


def review_citations(markdown, research: ResearchResult):
    evidence = {item.citation: item for item in research.evidence}
    try:
        body, markers, definitions = split_markdown(markdown, evidence)
    except CitationError as exc:
        return {"valid": False, "needs_references": False, "issues": [str(exc)], "used": []}
    issues = []
    missing = markers - definitions
    if missing:
        issues.append("Missing reference definitions for " + ", ".join(sorted(missing)) + ".")
    if REFERENCE_HEADING not in markdown.splitlines():
        issues.append("The article is missing its References section.")
    if not markers:
        issues.append("Add at least one verified inline citation before approval.")
    supported = {
        key: {match.upper() for match in CVE_PATTERN.findall(f"{item.cve or ''} {item.title} {item.excerpt}")}
        for key, item in evidence.items()
    }
    paragraphs = [" ".join(line for line in block.splitlines() if not line.lstrip().startswith("#"))
                  for block in re.split(r"\n\s*\n", body)]
    for number, paragraph in enumerate((text for text in paragraphs if text.strip()), 1):
        cited = set(CITATION.findall(paragraph))
        if not cited:
            issues.append(f"Paragraph {number} has no inline citation. Check its claims against the evidence.")
            continue
        identifiers = {match.upper() for match in CVE_PATTERN.findall(paragraph)}
        if identifiers - set().union(*(supported[key] for key in cited)):
            issues.append(f"Paragraph {number} mentions a CVE absent from its cited evidence.")
    found = {match.upper() for match in CVE_PATTERN.findall(body)}
    unsupported = found - set().union(*supported.values())
    if unsupported:
        issues.append("No collected evidence supports these CVE references: " + ", ".join(sorted(unsupported)) + ".")
    needs_references = markdown != render_article(body, markers | definitions, evidence)
    if needs_references and not missing and REFERENCE_HEADING in markdown.splitlines():
        issues.append("Save a manual revision to rebuild the References section.")
    return {"valid": bool(markers) and not needs_references,
            "needs_references": needs_references, "issues": issues, "used": sorted(markers)}
