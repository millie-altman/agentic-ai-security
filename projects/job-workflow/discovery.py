"""Read public job boards and normalize postings for the local workflow."""

from datetime import date
from difflib import SequenceMatcher
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
import json
import re
from urllib.parse import parse_qsl, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


ENDPOINTS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{board}?mode=json&skip={offset}&limit=100",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{board}?includeCompensation=true",
    "smartrecruiters": ("https://api.smartrecruiters.com/v1/companies/{board}/postings"
                        "?offset={offset}&limit=100"),
}
SMART_DETAIL = "https://api.smartrecruiters.com/v1/companies/{board}/postings/{posting}"
WORK_MODELS = {"remote", "hybrid", "onsite"}
TRIPWIRE = re.compile(
    r"ignore (?:all |the )?(?:previous|prior) instructions|system prompt|send your resum[eé] to|"
    r"\b(?:social security number|bank account details|check cashing|upfront (?:fee|payment))\b",
    re.IGNORECASE,
)


def validate_sources(sources):
    if not isinstance(sources, list) or len(sources) > 5:
        raise ValueError("Configure up to five approved job sources.")
    seen = set()
    for source in sources:
        if (not isinstance(source, dict) or source.keys() != {"provider", "board", "company"}
                or not all(isinstance(value, str) and value.strip() for value in source.values())
                or source["provider"] not in ENDPOINTS
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", source["board"])):
            raise ValueError("Each approved source needs a provider, board slug, and company.")
        key = source["provider"], source["board"].casefold()
        if key in seen:
            raise ValueError("List each approved board once.")
        seen.add(key)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_feed(url):
    opener = build_opener(NoRedirect())
    with opener.open(Request(url, headers={"Accept": "application/json"}), timeout=5) as response:
        body = response.read(8_000_001)
    if len(body) > 8_000_000:
        raise ValueError("The public job feed exceeded the response limit.")
    return json.loads(body)


class VisibleText(HTMLParser):
    void = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
            "param", "source", "track", "wbr"}

    def __init__(self):
        super().__init__()
        self.parts = []
        self.stack = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        hidden = (tag in {"script", "style", "template", "noscript", "head", "svg", "iframe"}
                  or "hidden" in attrs or attrs.get("aria-hidden") == "true"
                  or re.search(r"display\s*:\s*none|visibility\s*:\s*hidden|"
                               r"font-size\s*:\s*0\b|opacity\s*:\s*0\b", attrs.get("style") or "",
                               re.IGNORECASE))
        if not self.stack and not hidden and tag in {"br", "li", "p", "div", "h2", "h3"}:
            self.parts.append("\n")
        if tag not in self.void and (self.stack or hidden):
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.stack:
            while self.stack.pop() != tag:
                pass

    def handle_data(self, data):
        if not self.stack:
            self.parts.append(data)


def plain_html(value):
    parser = VisibleText()
    parser.feed(unescape(value))
    parser.close()
    return "".join(parser.parts).strip()


def identity(url):
    parsed = urlsplit(url.strip())
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or re.search(r"[\s\\\x00-\x1f\x7f]", url.strip())):
        raise ValueError("Each posting needs an HTTPS URL without credentials.")
    query = sorted((key, value) for key, value in parse_qsl(parsed.query)
                   if not key.lower().startswith("utm_")
                   and key.lower() not in {"trk", "trackingid", "gh_src", "fbclid"})
    return f"{parsed.netloc.lower()}{parsed.path.rstrip('/')}?{urlencode(query)}"


def date_field(value):
    return date.fromisoformat(value[:10]) if value else None


def normalize(job):
    result = dict(job)
    for field in ("url", "company", "title", "source", "location"):
        result[field] = (job.get(field) or "").strip()
    if not all(result[field] for field in ("url", "company", "title")):
        raise ValueError("Each posting needs a URL, company, and title.")
    result["source"] = result["source"] or "Manual"
    result["description_raw"] = (job.get("description_raw") or job.get("description") or "").strip()
    if not result["description_raw"]:
        raise ValueError("Each posting needs a description.")
    result["requirements"] = job.get("requirements") or job.get("required") or []
    for field in ("preferred", "questions"):
        result[field] = job.get(field) or []
    work_model = (job.get("work_model") or "").lower().replace("-", "")
    result["work_model"] = work_model if work_model in WORK_MODELS else "unknown"
    for field in ("posted_date", "expires_on"):
        value = date_field(job.get(field))
        result[field] = value.isoformat() if value else None
    for field in ("ats_platform", "salary_range", "industry", "seniority"):
        if job.get(field) is not None and not isinstance(job[field], str):
            raise ValueError(f"Posting field '{field}' must be text.")
        result[field] = job.get(field) or None
    result["job_id"] = sha256(identity(result["url"]).encode()).hexdigest()[:12]
    result["state"] = "Discovered"
    # Existing scoring and application code uses these field names.
    result["description"] = result["description_raw"]
    result["required"] = result["requirements"]
    return result


def from_provider(provider, company, raw):
    job = {"company": company, "source": provider.capitalize(), "ats_platform": provider}
    if provider == "greenhouse":
        if raw.get("internal_job_id", True) is None:
            return None
        job.update(title=raw["title"], url=raw["absolute_url"],
                   location=(raw.get("location") or {}).get("name"),
                   description_raw=plain_html(raw.get("content") or ""),
                   posted_date=raw.get("first_published"), expires_on=raw.get("application_deadline"))
    elif provider == "lever":
        sections = [raw.get("descriptionPlain"), *(
            plain_html(section.get("content") or "") for section in raw.get("lists", [])
        ), raw.get("additionalPlain")]
        job.update(title=raw["text"], url=raw["hostedUrl"],
                   description_raw="\n".join(filter(None, sections)),
                   location=(raw.get("categories") or {}).get("location"),
                   work_model=raw.get("workplaceType"), salary_range=raw.get("salaryDescriptionPlain"))
    elif provider == "ashby":
        if raw.get("isListed") is False:
            return None
        job.update(title=raw["title"], url=raw["jobUrl"], location=raw.get("location"),
                   description_raw=raw.get("descriptionPlain"), posted_date=raw.get("publishedAt"),
                   work_model=raw.get("workplaceType") or ("remote" if raw.get("isRemote") else None),
                   salary_range=(raw.get("compensation") or {}).get("compensationTierSummary"))
    else:
        if raw.get("active") is False:
            return None
        sections = (raw.get("jobAd") or {}).get("sections") or {}
        description = {field: plain_html((sections.get(field) or {}).get("text") or "")
                       for field in ("jobDescription", "qualifications", "additionalInformation")}
        location = raw.get("location") or {}
        job.update(title=raw["name"], url=raw.get("postingUrl") or raw.get("applyUrl"),
                   posted_date=raw.get("releasedDate"),
                   industry=(raw.get("industry") or {}).get("label"),
                   location=", ".join(location[field] for field in ("city", "region", "country")
                                      if location.get(field)),
                   work_model="remote" if location.get("remote") is True else None,
                   description_raw="\n".join(filter(None, description.values())))
    return normalize(job)


def fetch_board(source, titles):
    provider, board, company = (source[field] for field in ("provider", "board", "company"))
    jobs = []
    skipped = 0
    details = 0
    for offset in range(0, 1000, 100):
        payload = read_feed(ENDPOINTS[provider].format(board=board, offset=offset))
        if provider == "lever":
            rows = payload
        else:
            field = "content" if provider == "smartrecruiters" else "jobs"
            rows = payload.get(field) if isinstance(payload, dict) else None
        if not isinstance(rows, list):
            raise ValueError(f"{provider.capitalize()} returned an invalid job feed.")
        for row in rows:
            if provider == "smartrecruiters":
                if (not isinstance(row, dict) or not isinstance(row.get("name"), str)
                        or not re.fullmatch(r"[A-Za-z0-9-]{1,80}", str(row.get("id", "")))):
                    skipped += 1
                    continue
                if not any(phrase(title, row["name"]) for title in titles):
                    continue
                if details >= 25:
                    raise ValueError("The SmartRecruiters board exceeded the refresh detail limit.")
                details += 1
                row = read_feed(SMART_DETAIL.format(board=board, posting=row["id"]))
            try:
                job = from_provider(provider, company, row)
                if job and safe_posting(job):
                    jobs.append(job)
                elif job:
                    skipped += 1
            except (AttributeError, KeyError, TypeError, ValueError):
                skipped += 1
        if provider not in {"lever", "smartrecruiters"} or len(rows) < 100:
            return jobs, skipped
    raise ValueError("The board exceeded the refresh pagination limit.")


def safe_posting(job):
    content = (job["company"], job["title"], job["location"], job["description_raw"],
               *job["requirements"], *job["preferred"], *job["questions"])
    return not any(TRIPWIRE.search(value) for value in content)


def phrase(term, content):
    pattern = r"(?<!\w)" + re.escape(term.strip()).replace(r"\ ", r"\s+") + r"(?!\w)"
    return bool(term.strip() and re.search(pattern, content, re.IGNORECASE))


def title_terms(settings):
    return list(dict.fromkeys(title.strip() for title in
                             settings["titles"] + settings.get("title_synonyms", []) if title.strip()))


def search_query(title, settings):
    skills = [skill.strip() for skill in settings["skills"] if skill.strip()][:3]
    skill_clause = " OR ".join(f'"{skill}"' for skill in skills)
    return " ".join(filter(None, (f'"{title}"', settings["location"].strip(),
                                  f"({skill_clause})" if skill_clause else "")))


def posting_text(value):
    return " ".join(re.findall(r"\w+", value.casefold()))


def deal_breakers(job, settings):
    text = "\n".join(job[field] for field in ("title", "location", "description_raw"))
    return [term for term in settings.get("deal_breakers", []) if phrase(term, text)]


def eligible(job, settings, today, *, include_conflicts=False):
    posted = date_field(job["posted_date"])
    expires = date_field(job["expires_on"])
    company = posting_text(job["company"])
    text = "\n".join(job[field] for field in ("title", "location", "description_raw"))
    return (
        safe_posting(job) and not job.get("expired")
        and (expires is None or expires >= today)
        and (posted is None or (today - posted).days <= settings.get("max_posting_age_days", 30))
        and company not in {posting_text(name) for name in settings.get("excluded_companies", [])}
        and not any(phrase(term, text) for term in settings["exclude"])
        and (include_conflicts or not deal_breakers(job, settings))
    )


def select_jobs(jobs, settings, today=None, *, include_conflicts=False):
    today = today or date.today()
    seen = set()
    groups = {}
    for job in jobs:
        if not job.get("url") and not job.get("title"):
            continue
        job = normalize(job)
        if job["job_id"] in seen or not eligible(job, settings, today, include_conflicts=include_conflicts):
            continue
        key = tuple(posting_text(job[field]) for field in ("company", "title", "location"))
        description = posting_text(job["description_raw"]).split()[:1000]
        candidates = groups.setdefault(key, [])
        if any(description == prior or (min(len(description), len(prior)) >= 12 and
               SequenceMatcher(None, prior, description, autojunk=False).ratio() >= 0.88)
               for prior in candidates):
            continue
        candidates.append(description)
        seen.add(job["job_id"])
        yield job
