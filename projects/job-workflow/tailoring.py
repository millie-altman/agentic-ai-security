"""Propose local résumé edits grounded in the saved base résumé."""

import re

import ats


TECHNICAL_EQUIVALENTS = {
    "JavaScript", "TypeScript", "AWS", "GCP", "Azure", "Kubernetes", "PostgreSQL",
    "React", "Node.js", "Infrastructure as Code", "Security Information and Event Management",
    "Identity and Access Management", "SOC 2",
}
BULLET = re.compile(r"^\s*[-*•]\s+")
HEADINGS = {
    "summary": "summary", "professional summary": "summary", "profile": "summary",
    "skills": "skills", "technical skills": "skills", "core competencies": "skills",
    "experience": "experience", "work experience": "experience",
    "professional experience": "experience", "employment history": "experience",
    "education": "education", "certifications": "certifications", "projects": "projects",
}
SCORE_SETTINGS = (
    "titles", "title_synonyms", "skills", "seniority", "experience_years",
    "experience_industries", "location", "work_model", "salary_range", "match_weights",
)


def scoring_profile(settings):
    return {key: settings[key] for key in SCORE_SETTINGS if key in settings}


def suggestions(base, rows):
    lines = base.splitlines()
    relevant = [row["term"] for row in rows
                if row["status"] in {"Present", "Present but weak"}
                and row["priority"] in {"Required", "Preferred"}]
    items = []
    used = set()

    def add(kind, indexes, after, reason, terms, *, edit_only=False):
        if used.intersection(indexes):
            return
        used.update(indexes)
        items.append({"id": str(len(items) + 1), "kind": kind, "indexes": indexes,
                      "before": "\n".join(lines[index] for index in indexes), "after": after,
                      "reason": reason, "keywords": terms, "edit_only": edit_only})

    section = ""
    for index, line in enumerate(lines):
        heading = HEADINGS.get(line.strip(" #:\t").casefold())
        if heading:
            section = heading
            continue
        if section == "skills" and ("," in line or ";" in line):
            delimiter = ";" if ";" in line else ","
            parts = [part.strip() for part in line.split(delimiter)]
            ordered = sorted(parts, key=lambda part: not any(ats.occurrences(term, part) for term in relevant))
            if ordered != parts:
                add("Skills order", [index], f"{delimiter} ".join(ordered),
                    "Move existing job-relevant skills earlier in the list.",
                    [term for term in relevant if ats.occurrences(term, line)])
        if section != "summary" and not BULLET.match(line):
            continue
        rewritten = line
        changed = []
        for term in relevant:
            if term in TECHNICAL_EQUIVALENTS and not ats.pattern(term).search(rewritten):
                for variant in ats.ALIASES[term]:
                    rewritten, count = ats.pattern(variant).subn(lambda _: term, rewritten)
                    if count:
                        changed.append(term)
        if rewritten != line:
            kind = "Summary wording" if section == "summary" else "Bullet wording"
            add(kind, [index], rewritten, "Use the posting’s equivalent wording for existing experience.", changed)

    for index in range(len(lines) - 1):
        first, second = lines[index:index + 2]
        if BULLET.match(first) and BULLET.match(second):
            terms = [term for term in relevant if ats.occurrences(term, second)]
            if terms and not any(ats.occurrences(term, first) for term in relevant):
                add("Bullet order", [index, index + 1], f"{second}\n{first}",
                    "Lead with the more relevant bullet and de-emphasize the other.", terms)

    for index, line in enumerate(lines):
        terms = [term for term in relevant if ats.occurrences(term, line)]
        if index not in used and BULLET.match(line) and terms and not any(char.isdigit() for char in line):
            add("Quantification prompt", [index], "",
                "If you can verify a scope or outcome, edit this bullet to include it.", terms, edit_only=True)
            break
    return items[:12]


def assemble(base, items, decisions):
    if not items:
        if decisions != {}:
            raise ValueError("There are no suggestions to apply.")
        return base
    if not isinstance(decisions, dict) or decisions.keys() != {item["id"] for item in items}:
        raise ValueError("Choose accept, edit, or reject for every suggestion.")
    lines = base.splitlines()
    for item in sorted(items, key=lambda item: item["indexes"][0], reverse=True):
        decision = decisions[item["id"]]
        if not isinstance(decision, dict) or decision.get("choice") not in ("accept", "edit", "reject"):
            raise ValueError("Use accept, edit, or reject for each suggestion.")
        choice = decision["choice"]
        if choice == "reject":
            continue
        if choice == "accept" and item["edit_only"]:
            raise ValueError("Quantification requires your verified edit or a rejection.")
        replacement = decision.get("text") if choice == "edit" else item["after"]
        if not isinstance(replacement, str) or not replacement.strip() or len(replacement) > 4000:
            raise ValueError("Each edit requires 1 to 4,000 characters of reviewed text.")
        start, end = item["indexes"][0], item["indexes"][-1] + 1
        lines[start:end] = replacement.splitlines()
    return "\n".join(lines)


def formatting(text):
    headings = {HEADINGS[line.strip(" #:\t").casefold()] for line in text.splitlines()
                if line.strip(" #:\t").casefold() in HEADINGS}
    dates = set()
    for line in text.splitlines():
        if re.search(r"\b(?:19|20)\d{2}\s*[-–—]\s*(?:(?:19|20)\d{2}|present)\b", line, re.I):
            dates.add("year")
        if re.search(r"\b(?:0?[1-9]|1[0-2])/(?:19|20)\d{2}\b", line):
            dates.add("month/year")
        if re.search(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? (?:19|20)\d{2}\b",
                     line, re.I):
            dates.add("named month")
    checks = [
        "Standard headings detected: " + (", ".join(sorted(headings)) or "none; review section labels"),
        "Review mixed date formats: " + ", ".join(sorted(dates)) if len(dates) > 1
        else "No mixed date formats detected in recognized dates.",
        "Review possible table, image, or column markers."
        if re.search(r"(?m)^\s*\|.*\||!\[[^]]*\]\(|\t|[^\s] {4,}[^\s]", text)
        else "No obvious table, image, or column markers found in the text.",
        "In the final export, verify a single column, standard fonts, and a length of one to two pages.",
    ]
    return checks
