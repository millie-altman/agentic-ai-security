"""Draft a cover letter using cited posting details and approved résumé evidence."""

import re

import ats


TONES = {
    "professional": ("Dear Hiring Team,", "Thank you for considering my application. I would welcome an interview to discuss how my experience relates to this role.", "Sincerely,"),
    "warm": ("Hello Hiring Team,", "Thank you for taking the time to read my application. I’d be glad to speak with you about the role and hear more about your team’s priorities.", "Best,"),
    "direct": ("Dear Hiring Team,", "I would welcome an interview to discuss the role and the experience outlined above. Thank you for your consideration.", "Regards,"),
}
PROMPT = re.compile(r"\[[^\[\]\n]+\]")


def words(text):
    return len(re.findall(r"\b[\w]+(?:[’'-][\w]+)*\b", text))


def draft(job, rows, tone):
    greeting, closing, signoff = TONES[tone]
    title, company = job["title"], job["company"]
    evidence = []
    for row in rows:
        if (row["priority"] in {"Required", "Preferred"} and row["status"] == "Present"
                and row["evidence"] and row["evidence"] not in evidence):
            evidence.append(row["evidence"])
    opening = (f"I am applying for the {title} position at {company}. "
               "[Use about 50 words for the opening. Explain what drew you to this specific role "
               "and how that interest connects to your experience.]")
    paragraphs = []
    for line in evidence[:2]:
        line = line.strip("-*• ")
        if not line.endswith((".", "!", "?")):
            line += "."
        paragraphs.append(
            f"One example from my résumé is: “{line}” "
            "[Develop the evidence in 60–90 words. Connect this example to one responsibility in the posting. "
            "Describe what you did and the outcome using details supported by the approved résumé.]"
        )
    if not paragraphs:
        paragraphs.append(
            "[Choose one or two experiences from the approved résumé that relate to the posting. "
            "Explain your contribution and its result using details already established in the résumé.]"
        )
    source = None
    if job.get("company_info"):
        source = dict(job["company_info"])
    else:
        detail = next((line.strip() for section, line, _, _ in ats.posting_lines(job)
                       if section == "Responsibilities" and 25 <= len(line) <= 300), "")
        if detail:
            source = {"fact": detail, "url": job["url"], "verified": True}
    if source and source["verified"]:
        company_paragraph = (f"A detail that stood out in the source is “{source['fact']}” "
                             "[Use about 50 words to explain why this detail about the company or team matters to you.]")
    else:
        company_paragraph = (
            "[Add one specific, verified detail about the company or team from an official source. "
            "Explain how it connects to your motivation for this role.]"
        )
    return "\n\n".join((greeting, opening, *paragraphs, company_paragraph, closing,
                        signoff + "\n[Your name]")), source


def paragraph_map(text, rows):
    result = []
    for number, paragraph in enumerate(re.split(r"\n\s*\n", text.strip()), 1):
        matches = []
        for row in rows:
            if row["priority"] not in {"Required", "Preferred"} or not ats.occurrences(row["term"], paragraph):
                continue
            matches.append({"term": row["term"], "priority": row["priority"],
                            "evidence": row["evidence"] if row["status"] == "Present" else ""})
        result.append({"paragraph": number, "requirements": matches})
    return result
