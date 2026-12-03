"""Prepare application field proposals from user-pasted labels and approved materials."""

import re
from urllib.parse import parse_qsl, unquote, urlsplit

import ats
import discovery
import intake


SHARED = {
    "boards.greenhouse.io": "greenhouse", "job-boards.greenhouse.io": "greenhouse",
    "jobs.lever.co": "lever", "jobs.eu.lever.co": "lever", "jobs.ashbyhq.com": "ashby",
    "jobs.smartrecruiters.com": "smartrecruiters", "careers.smartrecruiters.com": "smartrecruiters",
}
SENSITIVE = re.compile(
    r"authori[sz]|eligible|eligibility|visa|sponsor|immigrat|citizen|nationality|salary|compensation|"
    r"pay expectation|desired pay|pay rate|demograph|ethnic|race|gender|sex|pronoun|veteran|disabil|"
    r"criminal|convict|felony|background|consent|attest|signature|sign here|electronic sign|"
    r"certify|acknowledg|terms|agree|privacy policy|declaration|affirm|"
    r"social security|\bssn\b|date of birth|\bdob\b|passport|driver.s licen|government id|"
    r"medical|health|religio|bank|payment|credit card|password|\bmfa\b|clearance|\beeo\b|"
    r"\bage\b|birth|marital|\bi-9\b|right to work|work status|reference check",
    re.I,
)
AUTO = re.compile(
    r"^(?:(?:legal |preferred |first |middle |last |full |candidate )?name|"
    r"(?:email|phone)(?: address| number)?|mobile(?: phone)?|address(?: line [12])?|"
    r"city|state|region|country|zip(?: code)?|postal code|"
    r"linkedin(?: profile)?(?: url)?|github(?: url)?|website|portfolio(?: url)?|"
    r"(?:current |previous )?(?:employer|job title|company|school|degree)|"
    r"education|work history|(?:employment |graduation )?(?:start |end )?(?:date|year))$",
    re.I,
)
FREE_TEXT = re.compile(r"^(?:why|tell us|describe|explain|what|how|provide an example|additional information)\b", re.I)


def destination(url, posting):
    discovery.identity(url)
    target, origin = urlsplit(url), urlsplit(posting)
    if target.port not in {None, 443} or target.fragment:
        raise ValueError("Use a direct HTTPS form URL without a nonstandard port or fragment.")
    decoded = unquote(target.path)
    if (decoded.count("/") != target.path.count("/") or "\\" in decoded
            or any(part in {".", ".."} for part in decoded.split("/"))):
        raise ValueError("Use the form's direct path without encoded separators or relative segments.")
    if any(re.search(r"token|session|password|credential|signature|^auth$|^code$", key, re.I)
           for key, _ in parse_qsl(target.query, keep_blank_values=True)):
        raise ValueError("Use a public form URL without session or authentication parameters.")
    source_provider, target_provider = SHARED.get(origin.hostname), SHARED.get(target.hostname)
    if target.hostname != origin.hostname and (not source_provider or source_provider != target_provider):
        raise ValueError("The form host is outside the employer or ATS destination reviewed for this posting.")
    if source_provider:
        tenant = origin.path.strip("/").split("/")[0].casefold()
        target_tenant = target.path.strip("/").split("/")[0].casefold()
        if not tenant or tenant != target_tenant:
            raise ValueError("The form URL belongs to a different or unknown ATS board.")
    return url


def proposal(label, profile_answers, resume, letter, keywords, materials, *, edited=None):
    signal = label.rstrip(" *:")
    normalized = re.sub(r"[-_]", " ", signal.casefold()).strip()
    row = {"label": label, "answer": "", "source": "", "confidence": "Manual", "flag": ""}
    if SENSITIVE.search(normalized):
        row.update(category="User-only", flag="Enter directly on the employer’s form.")
    elif normalized in {"resume", "résumé", "cv", "upload resume", "upload résumé", "upload cv",
                        "resume upload", "résumé upload", "cv upload", "cover letter",
                        "cover letter upload", "upload cover letter"}:
        key = "cover" if "cover" in normalized else "resume"
        row.update(category="Auto-fill candidate", answer=materials[key]["version"],
                   source="Approved attachment", confidence="High")
    elif AUTO.fullmatch(normalized):
        answer = profile_answers.get(normalized, "") if edited is None else edited
        row.update(category="Auto-fill candidate", answer=answer,
                   source="Confirmed profile" if edited is None else "User edit", confidence="Low")
        if not answer and edited is None and normalized in {"email", "email address"}:
            emails = set(re.findall(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", resume))
            if len(emails) == 1:
                answer = emails.pop()
                row.update(answer=answer, source="Approved résumé")
        if answer and " ".join(answer.casefold().split()) in " ".join(resume.casefold().split()):
            row["confidence"] = "High"
        elif answer:
            row["flag"] = "No exact match in the approved résumé. Verify spelling, dates, and context."
        else:
            row.update(source="", flag="No matching confirmed answer. Review manually.")
    elif FREE_TEXT.search(normalized) or normalized.endswith("?"):
        candidate = ""
        source = ""
        if edited is None:
            if normalized.startswith("why"):
                paragraphs = re.split(r"\n\s*\n", letter)
                candidate = next((part for part in paragraphs[1:] if 20 <= len(part.split()) <= 110
                                  and not re.search(r"thank you|regards|sincerely", part, re.I)), "")
                source = "Approved cover letter" if candidate else ""
            else:
                candidate = next((item["evidence"] for item in keywords if item["status"] == "Present"
                                  and item["evidence"] and ats.occurrences(item["term"], label)), "")
                source = "Approved résumé" if candidate else ""
        else:
            candidate, source = edited, "User edit"
        row.update(category="Needs drafting", answer=candidate, source=source, confidence="Review",
                   flag="DRAFT · Review and adapt to the question." if candidate else "Draft a verified response manually.")
    else:
        row.update(category="User-only", flag="Unrecognized field. Review and answer directly on the employer’s form.")
    if edited and (row["category"] == "User-only" or row["source"] == "Approved attachment"):
        raise ValueError("Leave sensitive, unknown and attachment answer overrides blank.")
    intake.check_sensitive(row["answer"])
    return row


def rows(fields, answers, resume, letter, keywords, materials):
    if not isinstance(fields, list) or len(fields) > 150:
        raise ValueError("Supply a list of up to 150 application fields.")
    profile = {key.casefold().strip(): value for key, value in answers.items()}
    result = []
    for field in fields:
        if (not isinstance(field, dict) or not set(field) <= {"label", "answer"}
                or not isinstance(field.get("label"), str)
                or not isinstance(field.get("answer", ""), str)):
            raise ValueError("Each field needs a label and may include an answer.")
        label = field["label"].strip()
        edited = field.get("answer")
        if not label or len(label) > 500 or len(edited or "") > 5000:
            raise ValueError("Use field labels of 1–500 characters and answers of up to 5,000 characters.")
        intake.check_sensitive(label.rstrip(" *:"))
        result.append(proposal(label, profile, resume, letter, keywords, materials,
                               edited=edited.strip() if edited is not None else None))
    return result


def confirmation(job):
    return f"Submit this application to {job['company']} for {job['title']}."
