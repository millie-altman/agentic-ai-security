"""Explainable match scoring for a reviewed profile and a job posting."""

import re

from discovery import phrase


WEIGHTS = {"required": 35, "experience": 20, "title": 15, "industry": 10,
           "preferred": 10, "practical": 10}
LABELS = {"required": "Required skills", "experience": "Experience level and years",
          "title": "Title alignment", "industry": "Industry relevance",
          "preferred": "Preferred qualifications", "practical": "Location, work model and salary"}
SENIORITY = {"intern": 0, "entry": 1, "junior": 1, "associate": 1, "mid": 2,
             "intermediate": 2, "senior": 3, "lead": 4, "principal": 4, "staff": 4,
             "director": 5, "executive": 5}
YEARS = re.compile(r"\b(?:at least\s+|minimum(?: of)?\s+)?(\d{1,2})"
                   r"(?:\s*[-–]\s*\d{1,2}|\s*\+)?\s+years?\s+of\s+"
                   r"(?:relevant\s+|professional\s+)?experience\b", re.I)


def validate_weights(weights):
    if (not isinstance(weights, dict) or weights.keys() != WEIGHTS.keys()
            or any(type(value) is not int or value < 0 for value in weights.values())
            or sum(weights.values()) != 100):
        raise ValueError("Match weights must include all six components and total 100.")


def coverage(rows, priority):
    terms = [row for row in rows if row["priority"] == priority]
    if not terms:
        return None, "The posting has no identified qualifications at this priority."
    strong = sum(row["status"] == "Present" for row in terms)
    weak = sum(row["status"] == "Present but weak" for row in terms)
    return (strong + 0.5 * weak) / len(terms), f"{strong} supported and {weak} weak out of {len(terms)}."


def posting_level(job):
    return job.get("seniority") or next((name for name in SENIORITY if phrase(name, job["title"])), "")


def posting_years(job):
    supplied = job.get("minimum_years")
    if supplied is not None:
        return supplied
    required = "\n".join((*job.get("required", []), *(
        line for line in job["description"].splitlines()
        if re.search(r"\b(?:required|minimum|at least|must have)\b", line, re.I)
        and not re.search(r"\b(?:preferred|nice to have|optional)\b", line, re.I)
    )))
    estimates = {int(match.group(1)) for match in YEARS.finditer(required)}
    return next(iter(estimates)) if len(estimates) == 1 else None


def experience(job, settings):
    level = posting_level(job)
    target = settings.get("seniority", "").strip().lower()
    level = level.strip().lower()
    values, details = [], []
    if level in SENIORITY and target in SENIORITY:
        distance = abs(SENIORITY[level] - SENIORITY[target])
        values.append(1 if not distance else 0.5 if distance == 1 else 0)
        details.append(f"Posting level {level}, target level {target}.")
    years = posting_years(job)
    confirmed = settings.get("experience_years")
    if years is not None and confirmed is not None:
        values.append(min(1, confirmed / years) if years else 1)
        details.append(f"{confirmed} confirmed relevant years against {years} requested.")
    return (sum(values) / len(values) if values else None,
            " ".join(details) or "Comparable level or relevant years are unavailable.")


def title_fit(job, settings):
    for title in settings["titles"] + settings.get("title_synonyms", []):
        if phrase(title, job["title"]):
            return 1, f"Posting title matches {title.strip()}."
    return 0, "Posting title does not match a confirmed target title or synonym."


def industry_fit(job, settings):
    industries = settings.get("experience_industries", [])
    industry = job.get("industry", "")
    if not industries or not industry:
        return None, "Comparable posting industry or confirmed industry experience is unavailable."
    matches = any(phrase(name, industry) for name in industries)
    return float(matches), f"Posting industry {industry} {'matches' if matches else 'differs from'} confirmed experience."


def salary_bounds(value):
    match = re.fullmatch(r"\s*([A-Z]{3})\s+(\d+(?:\.\d+)?)(k?)\s*(?:[-–]\s*(\d+(?:\.\d+)?)(k?))?\s*/\s*(year|hour)\s*",
                         value or "", re.I)
    if not match:
        return None
    currency, low, low_k, high, high_k, period = match.groups()
    if high and bool(low_k) != bool(high_k):
        return None
    multiplier = 1000 if low_k else 1
    low, high = float(low) * multiplier, float(high or low) * multiplier
    return (currency.upper(), period.lower(), low, high) if low <= high else None


def practical_fit(job, settings):
    values, details = [], []
    model, preference = job["work_model"], settings.get("work_model")
    if model != "unknown" and preference in {"remote", "hybrid", "onsite"}:
        values.append(float(model == preference))
        details.append(f"Posting work model {model}, preferred {preference}.")
    location = settings["location"].strip()
    if location and job["location"] and model != "remote":
        city = location.split(",")[0].strip()
        matches = phrase(city, job["location"])
        values.append(float(matches))
        details.append(f"Posting location {job['location']}, preferred {location}.")
    desired = salary_bounds(settings.get("salary_range"))
    offered = salary_bounds(job["salary_range"])
    if desired and offered and desired[:2] == offered[:2]:
        overlap = max(desired[2], offered[2]) <= min(desired[3], offered[3])
        values.append(float(overlap))
        details.append("Salary ranges overlap." if overlap else "Salary ranges do not overlap.")
    return (sum(values) / len(values) if values else None,
            " ".join(details) or "Comparable location, work model or salary is unavailable.")


def score(job, settings, rows, conflicts):
    weights = settings.get("match_weights", WEIGHTS)
    estimates = {
        "required": coverage(rows, "Required"), "experience": experience(job, settings),
        "title": title_fit(job, settings), "industry": industry_fit(job, settings),
        "preferred": coverage(rows, "Preferred"), "practical": practical_fit(job, settings),
    }
    components = []
    for key in WEIGHTS:
        weight = weights[key]
        fraction, detail = estimates[key]
        components.append({"label": LABELS[key], "weight": weight,
                           "points": round(weight * (0.5 if fraction is None else fraction), 2),
                           "known": fraction is not None, "detail": detail})
    total = round(sum(item["points"] for item in components))
    if conflicts:
        total = min(total, 40)
    band = "Strong" if total >= 80 else "Good" if total >= 65 else "Stretch" if total >= 50 else "Weak"
    fields = (
        len(job["description"].split()) >= 40,
        any(row["priority"] == "Required" for row in rows),
        any(row["priority"] == "Preferred" for row in rows),
        bool(posting_level(job) or posting_years(job) is not None),
        bool(job.get("industry")), bool(job["location"] or job["work_model"] != "unknown"),
    )
    confidence = "High" if sum(fields) >= 5 else "Medium" if sum(fields) >= 3 else "Low"
    reasons = [f"{item['label']}: {item['detail']}" for item in sorted(
        (item for item in components if item["weight"]),
        key=lambda item: (not item["known"], -item["points"], -item["weight"]))[:3]]
    gaps = [f"Deal-breaker matched: {term}" for term in conflicts]
    gaps += [f"{row['priority']} keyword {row['term']}: {row['status']}"
             for row in rows if row["priority"] in {"Required", "Preferred"} and row["status"] != "Present"]
    gaps += [f"{item['label']}: {item['detail']}" for item in components
             if item["weight"] and item["points"] < item["weight"]
             and item["label"] not in {LABELS["required"], LABELS["preferred"]}]
    return {"total": total, "band": band, "confidence": confidence, "components": components,
            "reasons": reasons, "gaps": gaps[:3], "conflicts": conflicts}
