"""Build an evidence-backed keyword report from a posting and a confirmed profile."""

import re
from functools import lru_cache


ALIASES = {
    "JavaScript": ("JS", "ECMAScript"),
    "TypeScript": ("TS",),
    "AWS": ("Amazon Web Services",),
    "GCP": ("Google Cloud Platform", "Google Cloud"),
    "Azure": ("Microsoft Azure",),
    "Kubernetes": ("K8s",),
    "PostgreSQL": ("Postgres",),
    "React": ("React.js", "ReactJS"),
    "Node.js": ("NodeJS", "Node JS"),
    "CI/CD": ("continuous integration and continuous delivery", "continuous integration and deployment"),
    "Infrastructure as Code": ("IaC",),
    "Security Information and Event Management": ("SIEM",),
    "Identity and Access Management": ("IAM",),
    "Incident response": ("incident handling",),
    "Project Manager": ("project management",),
    "Product Manager": ("product management",),
    "PMP": ("Project Management Professional",),
    "SOC 2": ("SOC2",),
}
TERMS = (
    "Python", "Java", "C++", "C#", "Go", "Rust", "Ruby", "SQL", "Bash", "PowerShell", "Linux",
    "Docker", "Terraform", "Ansible", "Git", "GitHub Actions", "Jenkins", "CloudFormation",
    "Splunk", "Excel", "Tableau", "Power BI", "Salesforce", "SAP", "Figma", "Jira", "Scrum",
    "Agile", "Kanban", "ITIL", "DevOps", "SRE", "REST APIs", "GraphQL", "TCP/IP", "DNS",
    "CISSP", "CISM", "CompTIA Security+", "CPA", "HIPAA", "PCI DSS", "NIST", "ISO 27001",
    "Financial modeling", "Data analysis", "ETL", "Machine learning", "Threat modeling",
    "Vulnerability management", "Penetration testing", "Risk assessment", "Compliance",
    "Cloud Security Engineer", "Security Engineer", "Security Analyst", "Software Engineer",
    "Data Engineer", "Data Scientist", "Business Analyst", "Account Manager", "UX Designer",
)
TRANSFERABLE = {
    "AWS": ("Azure", "GCP"), "Azure": ("AWS", "GCP"), "GCP": ("AWS", "Azure"),
    "Terraform": ("CloudFormation", "Ansible"), "CloudFormation": ("Terraform",),
    "Power BI": ("Tableau",), "Tableau": ("Power BI",),
}
REQUIRED = re.compile(r"\b(?:required|requirements?|minimum|must have|essential|basic qualifications)\b", re.I)
PREFERRED = re.compile(r"\b(?:preferred|desirable|nice to have|bonus|plus|advantageous)\b", re.I)
HEADINGS = {
    "requirements": "Requirements", "required": "Requirements",
    "required qualifications": "Requirements", "minimum qualifications": "Requirements",
    "basic qualifications": "Requirements", "qualifications": "Requirements",
    "must have": "Requirements", "what you bring": "Requirements",
    "preferred": "Preferred qualifications", "preferred qualifications": "Preferred qualifications",
    "nice to have": "Preferred qualifications", "bonus points": "Preferred qualifications",
    "responsibilities": "Responsibilities", "what you'll do": "Responsibilities",
    "about us": "Description", "about the role": "Description", "benefits": "Description",
}
PRIORITY = {"Required": 0, "Preferred": 1, "Mentioned": 2}
STATUS = {
    "Present": "The résumé contains the keyword or a clear equivalent in this context.",
    "Present but weak": "The term appears only in a skills list or the confirmed profile. Verify a concrete example before emphasizing it.",
    "Gap (transferable)": "The résumé contains related experience. Confirm whether it transfers before adding this keyword.",
    "Gap (missing)": "No supporting résumé or profile evidence was found. Leave the keyword out.",
}
PM_CONTEXT = {
    "Project Manager": r"\b(?:project manager|project management|project deliverables|project schedule|project milestones|project budget|pmp)\b",
    "Product Manager": r"\b(?:product manager|product management|product roadmap|product strategy|product discovery)\b",
}
PM = re.compile(r"(?<!\w)PM(?!\w)")
CLOCK_PM = re.compile(r"\b\d{1,2}(?::\d{2})?\s*PM\b", re.I)


@lru_cache(maxsize=1024)
def pattern(term):
    parts = [re.escape(part) for part in term.split()]
    return re.compile(r"(?<![\w+#])" + r"\s+".join(parts) + r"(?![\w+#])", re.I)


def occurrences(term, text, context=None):
    variants = (term, *ALIASES.get(term, ()))
    if term in PM_CONTEXT:
        context = context or text
        other = next(key for key in PM_CONTEXT if key != term)
        if (re.search(PM_CONTEXT[term], context, re.I)
                and not re.search(PM_CONTEXT[other], context, re.I)):
            return len(PM.findall(CLOCK_PM.sub("", text))) + sum(
                len(pattern(variant).findall(text)) for variant in variants
            )
    if term == "Go":
        return len(re.findall(r"\b(?:Golang|Go programming|programming in Go|in Go\b|Go developer)\b", text))
    return sum(len(pattern(variant).findall(text)) for variant in variants)


def canonical(term):
    for name, variants in ALIASES.items():
        if any(term.casefold() == variant.casefold() for variant in (name, *variants)):
            return name
    return next((known for known in TERMS if known.casefold() == term.casefold()), term)


def posting_lines(job):
    title = job["title"]
    yield "Title", title, title, "Mentioned"
    section = "Description"
    for raw in job["description"].splitlines():
        line = raw.strip(" #•*\t-")
        if not line:
            continue
        heading, separator, remainder = line.partition(":")
        location = HEADINGS.get(heading.strip().casefold())
        if location and (separator or heading == line):
            section = location
            line = remainder.strip()
        elif separator and not remainder.strip() and len(heading.split()) <= 6:
            section = "Description"
        if not line:
            continue
        clauses = re.split(r";|(?<=[.!?])\s+", line)
        if REQUIRED.search(line) and PREFERRED.search(line):
            clauses = [part for clause in clauses for part in re.split(r",\s*|\s+but\s+", clause)]
        for clause in clauses:
            if PREFERRED.search(clause):
                priority = "Preferred"
            elif REQUIRED.search(clause) or section == "Requirements":
                priority = "Required"
            else:
                priority = "Preferred" if section == "Preferred qualifications" else "Mentioned"
            yield section, clause, f"{title}\n{line}", priority


def resume_lines(resume):
    skills = False
    for raw in resume.splitlines():
        line = raw.strip(" #•*\t-")
        if not line:
            continue
        heading, separator, remainder = line.partition(":")
        name = heading.strip().casefold()
        if name in {"skills", "technical skills", "core competencies", "tools"}:
            skills = True
            line = remainder.strip() if separator else ""
        elif name in {"experience", "work experience", "professional experience", "education",
                      "summary", "certifications", "projects", "employment history"}:
            skills = False
            line = remainder.strip() if separator else ""
        if line:
            yield line, skills


def evidence_for(term, resume, profile_skills):
    positive = [(line, weak) for line, weak in resume
                if not re.search(r"\b(?:no (?:prior )?experience|unfamiliar with|not proficient|"
                                 r"never (?:used|worked)|planning to learn)\b", line, re.I)]
    matches = [(line, weak) for line, weak in positive if occurrences(term, line)]
    strong = next((line for line, weak in matches if not weak), "")
    if strong:
        return "Present", strong
    if matches:
        return "Present but weak", matches[0][0]
    for skill in profile_skills:
        if canonical(skill.strip()).casefold() == term.casefold():
            return "Present but weak", skill
    for related in TRANSFERABLE.get(term, ()):
        for line, weak in positive:
            if not weak and occurrences(related, line):
                return "Gap (transferable)", line
    return "Gap (missing)", ""


def report(job, settings, resume):
    explicit = {}
    candidates = {term.casefold(): term for term in (*TERMS, *ALIASES)}
    for term in (*settings["titles"], *settings.get("title_synonyms", []), *settings["skills"]):
        if term.strip() and term.strip().casefold() != "pm":
            term = canonical(term.strip())
            candidates.setdefault(term.casefold(), term)
    for priority, field in (("Required", "required"), ("Preferred", "preferred")):
        for raw in job[field]:
            term = canonical(raw.strip())
            if not term or term.casefold() == "pm":
                continue
            known = [candidate for candidate in candidates.values() if occurrences(candidate, term)]
            for keyword in known or [term]:
                candidates.setdefault(keyword.casefold(), keyword)
                explicit.setdefault(keyword, priority)
    lines = list(posting_lines(job))
    evidence = list(resume_lines(resume))
    rows = []
    for term in candidates.values():
        placements = {}
        priority = explicit.get(term, "Mentioned")
        for section, line, context, line_priority in lines:
            count = occurrences(term, line, context)
            if count:
                placements[section] = placements.get(section, 0) + count
                priority = min(priority, line_priority, key=PRIORITY.get)
        if not placements and term not in explicit:
            continue
        if term in explicit:
            placements.setdefault(f"{explicit[term]} terms (source)", 0)
        status, supporting_text = evidence_for(term, evidence, settings["skills"])
        rows.append({"term": term, "priority": priority, "frequency": sum(placements.values()),
                     "placements": placements, "status": status, "evidence": supporting_text,
                     "explanation": STATUS[status]})
    unresolved_pm = {}
    for section, line, context, _ in lines:
        count = len(PM.findall(CLOCK_PM.sub("", line)))
        if count and sum(bool(re.search(signal, context, re.I)) for signal in PM_CONTEXT.values()) != 1:
            unresolved_pm[section] = unresolved_pm.get(section, 0) + count
    if unresolved_pm:
        rows.append({"term": "PM", "priority": "Mentioned", "frequency": sum(unresolved_pm.values()),
                     "placements": unresolved_pm, "status": "Gap (missing)", "evidence": "",
                     "explanation": "PM is ambiguous here. Verify whether it means project manager, product manager, or another term."})
    return sorted(rows, key=lambda row: (PRIORITY[row["priority"]], -row["frequency"],
                                        "Title" not in row["placements"], row["term"].casefold()))


def placement_text(row):
    return ", ".join(f"{section} ({count})" if count else section
                     for section, count in row["placements"].items())
