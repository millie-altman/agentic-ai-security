"""Local, human-reviewed job application workflow."""

import argparse
from base64 import b64encode
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus, urlencode

import ats
import cover
import discovery
import form_assist
import intake
import scoring
import tailoring
import vault


LOCAL = Path(__file__).resolve().parent / "local"
STAGES = {
    "fit": "fit.md",
    "application": "application.md",
    "outreach": "outreach.md",
}
FORM_PACKAGE = "application.json"
INPUTS = {"resume": "resume.txt", "profile": "profile.json", "jobs": "jobs.json"}
BASE = "resume_base"
PROFILE_DRAFT = "profile.draft.json"
DISCOVERED = "discovered.json"
PROFILE = {
    "titles": [],
    "location": "",
    "companies": [],
    "skills": [],
    "exclude": [],
    "answers": {},
}
PREFERENCES = {
    "seniority": "", "work_model": "", "salary_range": "", "industries": [],
    "excluded_companies": [], "deal_breakers": [],
    "title_synonyms": [], "max_posting_age_days": 30, "job_sources": [],
}
JOB = {
    "company": "",
    "title": "",
    "url": "",
    "source": "",
    "location": "",
    "description": "",
    "required": [],
    "preferred": [],
    "questions": [],
}


def write_new(path, content):
    vault.write(path, content)


def read_json(path):
    return json.loads(vault.read(path).decode("utf-8-sig"))


def profile():
    draft = LOCAL / PROFILE_DRAFT
    return read_json(draft if vault.exists(draft) else LOCAL / INPUTS["profile"])


def resume():
    if vault.exists(LOCAL / BASE):
        return read_json(LOCAL / BASE)["text"].strip()
    content = vault.read(LOCAL / INPUTS["resume"]).decode("utf-8-sig").strip()
    if not content:
        raise ValueError("Import your résumé with 'import resume' first.")
    return content


def save_base(document, extension):
    if vault.exists(LOCAL / BASE) or (
        vault.exists(LOCAL / INPUTS["resume"]) and vault.read(LOCAL / INPUTS["resume"]).strip()
    ):
        raise ValueError("The base résumé is already stored and is read-only.")
    text = intake.extract(document, extension)
    try:
        write_new(LOCAL / BASE, json.dumps({
            "format": extension, "original": b64encode(document).decode("ascii"), "text": text,
        }))
    except FileExistsError as exc:
        raise ValueError("The base résumé is already stored and is read-only.") from exc


def intake_preview():
    text = resume()
    intake.check_sensitive(text)
    settings = {**PREFERENCES, **profile()}
    settings.pop("_confirmation", None)
    settings.setdefault("resume_profile", intake.parse(text))
    validate_input("profile", json.dumps(settings))
    reviewed = dict(settings)
    for field in ("title_synonyms", "max_posting_age_days", "job_sources"):
        if reviewed[field] == PREFERENCES[field]:
            del reviewed[field]
    revision = hashlib.sha256(json.dumps([text, reviewed], sort_keys=True).encode()).hexdigest()
    return settings, revision


def confirm_intake(revision):
    settings, expected = intake_preview()
    if not any(title.strip() for title in settings["titles"]):
        raise ValueError("Add at least one target job title before confirming intake.")
    if revision != expected:
        raise ValueError("Intake changed. Review the current profile before confirming.")
    settings["_confirmation"] = revision
    vault.write(LOCAL / INPUTS["profile"], json.dumps(settings, indent=2) + "\n", replace=True)


def intake_confirmed(revision):
    return read_json(LOCAL / INPUTS["profile"]).get("_confirmation") == revision


def confirmed_profile():
    settings, revision = intake_preview()
    if not intake_confirmed(revision):
        raise ValueError("Review and confirm intake before discovery or ranking.")
    return settings


def review_intake(_args):
    settings, revision = intake_preview()
    print(terminal_text(json.dumps(settings, indent=2, ensure_ascii=False)))
    print(f"Correct the profile if needed, then run confirm-intake {revision}")


def init(_args):
    LOCAL.mkdir(exist_ok=True)
    files = {
        "profile.json": json.dumps({**PROFILE, **PREFERENCES}, indent=2) + "\n",
        "jobs.json": json.dumps([JOB], indent=2) + "\n",
        "resume.txt": "",
    }
    for name, content in files.items():
        try:
            write_new(LOCAL / name, content)
        except FileExistsError:
            continue
    print("Encrypted inputs ready. Use 'show' to view templates and 'import' to update them.")
    if any((LOCAL / name).exists() for name in INPUTS.values()):
        print("Legacy plaintext inputs found. See the README for migration.")


def editable_path(args):
    if args.target in INPUTS:
        if args.id:
            raise ValueError("Profile, résumé, and job inputs do not take a job ID.")
        return LOCAL / INPUTS[args.target]
    if not args.id:
        raise ValueError("Supply the job ID for a draft or fit report.")
    return stage_path(case_dir(args.id), args.target)


def stage_path(folder, stage):
    structured = folder / FORM_PACKAGE
    return structured if stage == "application" and vault.exists(structured) else folder / STAGES[stage]


def show(args):
    if args.target == "resume":
        if args.id:
            editable_path(args)
        print(terminal_text(resume()))
        return
    if args.target == "profile":
        editable_path(args)
        settings = profile()
        settings.pop("_confirmation", None)
        print(terminal_text(json.dumps(settings, indent=2, ensure_ascii=False)))
        return
    path = editable_path(args)
    if path.name == FORM_PACKAGE:
        raw = vault.read(path)
        package = json.loads(raw)
        print(terminal_text("\n".join(application_preview(args.id, package))))
        print(f"Review hash: {hashlib.sha256(raw).hexdigest()}")
    else:
        print(terminal_text(vault.read(path).decode("utf-8-sig")))


def terminal_text(content):
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", content)


def validate_years(record, field):
    value = record.get(field)
    if value is not None and (type(value) not in {int, float} or not 0 <= value <= 100):
        raise ValueError(f"Field '{field}' must be a number from 0 to 100 or null.")


def validate_input(target, content):
    if target == "resume":
        return
    data = json.loads(content)
    if target == "jobs":
        if not isinstance(data, list):
            raise ValueError("Jobs must be a JSON array.")
        for record in data:
            if not isinstance(record, dict):
                raise ValueError("Each posting must be an object.")
            for field in (*JOB, "description_raw", "requirements", "work_model", "industry", "seniority",
                          "posted_date", "expires_on", "salary_range", "ats_platform", "expired"):
                value = record.get(field)
                if value is None and field not in record:
                    continue
                if value is None and field in {"posted_date", "expires_on", "salary_range", "ats_platform",
                                               "industry", "seniority"}:
                    continue
                if field in {"required", "requirements", "preferred", "questions"}:
                    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                        raise ValueError(f"Field '{field}' must contain a list of strings.")
                elif not isinstance(value, bool if field == "expired" else str):
                    raise ValueError(f"Invalid type for posting field '{field}'.")
            validate_years(record, "minimum_years")
            if "company_info" in record:
                validate_company_source(record["company_info"])
            if record.get("url") or record.get("title"):
                if not discovery.safe_posting(discovery.normalize(record)):
                    raise ValueError("A posting triggered a scam or instruction check. Review it before proceeding.")
        return
    for record in [data]:
        if not isinstance(record, dict):
            raise ValueError("Each JSON record must be an object.")
        fields = {**PROFILE, **{key: default for key, default in PREFERENCES.items()
                              if key in record and key != "job_sources"}}
        for field, default in fields.items():
            value = record.get(field)
            if not isinstance(value, type(default)):
                raise ValueError(f"Field '{field}' must be a {type(default).__name__}.")
            if isinstance(value, list) and not all(isinstance(item, str) for item in value):
                raise ValueError(f"Field '{field}' must contain strings.")
            if isinstance(value, dict) and not all(isinstance(item, str) for item in value.values()):
                raise ValueError(f"Field '{field}' must contain string answers.")
        if record.get("work_model", "") not in {"", "remote", "hybrid", "onsite", "any"}:
            raise ValueError("Use remote, hybrid, onsite, or any for work_model.")
        age = record.get("max_posting_age_days", 30)
        if type(age) is not int or age < 0:
            raise ValueError("Use a nonnegative integer for max_posting_age_days.")
        discovery.validate_sources(record.get("job_sources", []))
        tone = record.get("cover_letter_tone", "professional")
        if not isinstance(tone, str) or tone not in cover.TONES:
            raise ValueError("Choose professional, warm, or direct for cover_letter_tone.")
        validate_years(record, "experience_years")
        if "match_weights" in record:
            scoring.validate_weights(record["match_weights"])
        industries = record.get("experience_industries", [])
        if not isinstance(industries, list) or not all(isinstance(item, str) for item in industries):
            raise ValueError("Experience industries must be a list of strings.")
        if "resume_profile" in record:
            intake.validate_draft(record["resume_profile"])
        intake.check_sensitive(json.dumps(record, ensure_ascii=False).replace('":', ':'))
        for field in record["answers"]:
            intake.check_sensitive(f"{field}:")


def import_content(args):
    if args.target == "resume" and args.file:
        editable_path(args)
        save_base(args.file.read_bytes(), args.file.suffix.lower())
        print("Saved encrypted base résumé.")
        return
    if args.file:
        content = args.file.read_text(encoding="utf-8-sig")
    else:
        if sys.stdin.isatty():
            print("Paste the complete replacement, then press Ctrl+Z followed by Enter.")
        content = sys.stdin.read().removeprefix("\ufeff")
    save_content(args, content)
    print("Saved encrypted record.")


def save_content(args, content):
    path = editable_path(args)
    if args.target == "resume":
        save_base(content.encode("utf-8"), ".txt")
        return
    if not vault.exists(path):
        raise ValueError("Initialize the vault or generate the draft before importing.")
    if args.target in ("application", "outreach"):
        if vault.exists(path.parent / f"{args.target}.completed.json"):
            raise ValueError("The recorded draft is closed.")
    if not content.strip():
        raise ValueError("Import requires nonempty content.")
    if path.name == FORM_PACKAGE:
        save_application_fields(args.id, content)
        return
    if args.target in INPUTS:
        validate_input(args.target, content)
    if args.target == "profile":
        data = json.loads(content)
        data.pop("_confirmation", None)
        content = json.dumps(data, indent=2) + "\n"
        path = LOCAL / PROFILE_DRAFT
    vault.write(path, content, replace=True)


def google(query):
    return "https://www.google.com/search?q=" + quote_plus(query)


def search_links(settings):
    """Build browser searches for manual discovery."""
    location = settings["location"]
    for title in discovery.title_terms(settings):
        query = discovery.search_query(title, settings)
        yield f"{title} · Google Jobs", google(query + " jobs") + "&ibp=htl;jobs"
        yield f"{title} · LinkedIn Jobs", "https://www.linkedin.com/jobs/search/?" + urlencode(
            {"keywords": title, "location": location}
        )
        yield f"{title} · Indeed", "https://www.indeed.com/jobs?" + urlencode(
            {"q": title, "l": location}
        )
        yield f"{title} · employer postings", google(
            query + " (site:jobs.lever.co OR site:boards.greenhouse.io "
            "OR site:job-boards.greenhouse.io OR site:myworkdayjobs.com)"
        )
        for company in settings["companies"]:
            yield f"{title} · {company} careers", google(f'"{company}" careers {query}')


def refresh_sources(settings):
    sources = settings.get("job_sources", [])
    if not sources:
        raise ValueError("Add and confirm public job boards in your search profile first.")
    batches = []
    skipped = 0
    for source in sources:
        try:
            jobs, rejected = discovery.fetch_board(source, discovery.title_terms(settings))
        except (OSError, ValueError) as exc:
            raise ValueError(f"Could not refresh the {source['provider']} board '{source['board']}'.") from exc
        batches.append({"source": source, "jobs": jobs})
        skipped += rejected
    vault.write(LOCAL / DISCOVERED, json.dumps(batches), replace=True)
    return skipped


def discovered_jobs(settings, *, include_conflicts=False):
    approved = settings.get("job_sources", [])
    titles = discovery.title_terms(settings)
    batches = read_json(LOCAL / DISCOVERED) if vault.exists(LOCAL / DISCOVERED) else []
    return discovery.select_jobs(
        [
            *read_json(LOCAL / INPUTS["jobs"]),
            *(job for batch in batches if batch["source"] in approved for job in batch["jobs"]
              if any(discovery.phrase(title, job["title"]) for title in titles)),
        ],
        settings, include_conflicts=include_conflicts,
    )


def discover(args):
    settings = confirmed_profile()
    if getattr(args, "refresh", False):
        skipped = refresh_sources(settings)
        print(f"Refreshed approved boards. Skipped {skipped} malformed or flagged postings.")
    for job in discovered_jobs(settings):
        print(terminal_text(f"{job['job_id']}  {job['title']} · {job['company']} · {job['location']}\n"
                            f"  {job['url']}"))
    for label, url in search_links(settings):
        print(terminal_text(f"{label}\n  {url}"))


def keywords(rows):
    """Keep the shortlist and application snapshot term format."""
    for row in rows:
        evidence = row["evidence"] if row["status"] == "Present" else ""
        yield row["priority"], row["term"], evidence


def ats_report(job_id):
    folder = case_dir(job_id)
    path = folder / "ats_report.json"
    if vault.exists(path):
        saved = read_json(path)
        return saved["job"], saved["keywords"]
    settings = confirmed_profile()
    if vault.exists(folder / "posting.json"):
        snapshot = read_json(folder / "posting.json")
        return snapshot["job"], ats.report(snapshot["job"], settings, snapshot["resume"])
    for job in discovered_jobs(settings, include_conflicts=True):
        if job["job_id"] == job_id:
            return job, ats.report(job, settings, resume())
    raise ValueError("Find the job in your shortlist first.")


def ats_lines(rows):
    yield "| Keyword | Priority | Frequency | Placement | Classification | Evidence and explanation |"
    yield "| --- | --- | ---: | --- | --- | --- |"
    for row in rows:
        explanation = " ".join(filter(None, (row["evidence"], row["explanation"])))
        cells = (row["term"], row["priority"], str(row["frequency"]),
                 ats.placement_text(row), row["status"], explanation)
        yield "| " + " | ".join(cell.replace("|", r"\|") for cell in cells) + " |"
    if not rows:
        yield ""
        yield "No keywords identified. Add verified required and preferred terms to the posting."


def show_ats(args):
    job, rows = ats_report(args.id)
    print(terminal_text("\n".join([f"# ATS keyword report for {job['title']} at {job['company']}",
                                  "", *ats_lines(rows)])))


def job_key(url):
    return discovery.identity(url)


def shortlist(settings, resume_text):
    ranked = [match_job(job, settings, resume_text)
              for job in discovered_jobs(settings, include_conflicts=True)]
    return sorted(ranked, key=lambda row: (-row["score"]["total"],
                                           row["job"]["company"].casefold(), row["job"]["job_id"]))


def match_job(job, settings, resume_text):
    rows = ats.report(job, settings, resume_text)
    review = {"job": job, "keywords": rows,
              "score": scoring.score(job, settings, rows, discovery.deal_breakers(job, settings))}
    review["revision"] = hashlib.sha256(json.dumps(review, sort_keys=True).encode()).hexdigest()
    return review


def review_job(job_id, settings, resume_text):
    case_dir(job_id)
    for job in discovered_jobs(settings, include_conflicts=True):
        if job["job_id"] == job_id:
            return match_job(job, settings, resume_text)
    raise ValueError("Job is missing from the ranked list. Run rank to check the job ID.")


def decision_path(review):
    return case_dir(review["job"]["job_id"]) / f"selection-{review['revision']}.json"


def decision(review):
    path = decision_path(review)
    return read_json(path) if vault.exists(path) else {"state": "Scored", "reason": ""}


def select(args, *, reason=None):
    review = review_job(args.id, confirmed_profile(), resume())
    if args.revision != review["revision"]:
        raise ValueError("The posting or match report changed. Review the current score before deciding.")
    state = {"shortlist": "Shortlisted", "skip": "Skipped"}[args.choice]
    reason = (reason if reason is not None else args.reason or "").strip()
    if len(reason) > 1000 or (state == "Skipped" and not reason):
        raise ValueError("Enter a skip reason of 1 to 1,000 characters.")
    intake.check_sensitive(reason)
    path = decision_path(review)
    path.parent.mkdir(exist_ok=True)
    try:
        write_new(path, json.dumps({"state": state, "reason": reason, "revision": args.revision,
                                    "recorded_at": datetime.now(timezone.utc).isoformat()}))
    except FileExistsError as exc:
        raise ValueError("A selection is already recorded for this reviewed version.") from exc
    print(state)


def score_lines(result):
    yield f"{result['total']}/100 · {result['band']} · {result['confidence']} confidence"
    for part in result["components"]:
        unknown = " (neutral estimate)" if not part["known"] else ""
        yield f"- {part['label']}: {part['points']:g}/{part['weight']}{unknown}. {part['detail']}"
    if result["conflicts"]:
        yield "- Score capped at 40 due to a deal-breaker."
    for reason in result["reasons"]:
        yield f"  Reason: {reason}"
    for gap in result["gaps"]:
        yield f"  Gap: {gap}"


def rank(_args):
    results = shortlist(confirmed_profile(), resume())
    for review in results:
        job, score = review["job"], review["score"]
        case_id = job["job_id"]
        selected = decision(review)
        lines = [f"{case_id}  {job['title']} · {job['company']} · {job['location']}",
                 f"  {job['url']}", *score_lines(score), f"Checkpoint A: {selected['state']}"]
        if selected["state"] == "Scored":
            lines.append(f"  select {case_id} {review['revision']} shortlist")
            lines.append(f'  select {case_id} {review["revision"]} skip --reason "your reason"')
        elif selected["reason"]:
            lines.append(f"  Reason recorded: {selected['reason']}")
        print(terminal_text("\n".join(lines)))
    if not results:
        print("No postings passed the filters. Check imported jobs and your exclusions.")


def case_dir(case_id):
    if not re.fullmatch(r"[0-9a-f]{12}", case_id):
        raise ValueError("Use the 12-character job ID shown by rank.")
    return LOCAL / case_id


def prepare(args):
    settings, resume_text = confirmed_profile(), resume()
    review = review_job(args.id, settings, resume_text)
    if decision(review)["state"] != "Shortlisted":
        raise ValueError("Shortlist the current posting at Checkpoint A before preparing it.")
    job, score, rows = review["job"], review["score"], review["keywords"]
    folder = case_dir(args.id)
    folder.mkdir(exist_ok=True)
    report = [
        f"# {job['title']} at {job['company']}",
        "",
        f"- Posting: {job['url']}",
        f"- Source: {job['source']}",
        f"- Location: {job['location']}",
        *score_lines(score),
        "",
        "## ATS terms and résumé evidence",
        "",
    ]
    report.extend(ats_lines(rows))
    report.extend(["", "## Posting", "", job["description"], ""])
    snapshot = {"job": job, "terms": list(keywords(rows)), "resume": resume_text,
                "match_score": score, "selection_revision": review["revision"],
                "scoring_profile": tailoring.scoring_profile(settings)}
    snapshot_path = folder / "posting.json"
    snapshot_text = json.dumps(snapshot, indent=2) + "\n"
    try:
        write_new(snapshot_path, snapshot_text)
    except FileExistsError:
        if vault.read(snapshot_path) != snapshot_text.encode("utf-8"):
            raise ValueError("A case already exists for an earlier version of this posting.")
    ats_path = folder / "ats_report.json"
    ats_text = json.dumps({"job": job, "keywords": rows}, indent=2) + "\n"
    try:
        write_new(ats_path, ats_text)
    except FileExistsError:
        if vault.read(ats_path) != ats_text.encode("utf-8"):
            raise ValueError("A case already exists with an earlier ATS report.")
    write_new(folder / STAGES["fit"], "\n".join(report))
    print(f"Fit report ready. Run 'show fit {args.id}'.")


def fingerprint(path):
    return hashlib.sha256(vault.read(path)).hexdigest()


def tailoring_review(job_id):
    folder = case_dir(job_id)
    if not vault.exists(folder / STAGES["fit"]):
        raise ValueError("Shortlist the job and prepare its fit review before tailoring.")
    posting = read_json(folder / "posting.json")
    job, base = posting["job"], posting["resume"]
    settings = posting.get("scoring_profile")
    if settings is None:
        settings = tailoring.scoring_profile(confirmed_profile())
    rows = ats.report(job, settings, base)
    items = tailoring.suggestions(base, rows)
    revision = hashlib.sha256(json.dumps([base, job, items], sort_keys=True).encode()).hexdigest()
    return posting, settings, items, revision


def show_tailoring(args):
    posting, _, items, revision = tailoring_review(args.id)
    lines = [f"Résumé tailoring for {posting['job']['title']}", f"Revision: {revision}"]
    for item in items:
        lines.extend(["", f"{item['id']}. {item['kind']}", f"Before:\n{item['before']}",
                      f"After:\n{item['after'] or '(Supply verified wording)'}",
                      item["reason"], "Keywords: " + ", ".join(item["keywords"])])
    lines.extend(["", *tailoring.formatting(posting["resume"]), "",
                  "Decision JSON (replace reject with accept or edit as appropriate):",
                  json.dumps({item["id"]: {"choice": "reject"} for item in items}, indent=2)])
    print(terminal_text("\n".join(lines)))


def resume_versions(job_id):
    return material_versions(job_id, "resume", "txt")


def material_versions(job_id, kind, suffix):
    versions = [path.name.removesuffix(".dpapi")
                for path in case_dir(job_id).glob(f"{kind}_*.{suffix}.dpapi")
                if re.fullmatch(rf"{kind}_[a-z0-9_]+_\d{{4}}-\d{{2}}-\d{{2}}_v[1-9]\d*\.{suffix}\.dpapi",
                                path.name)]
    return sorted(versions, key=lambda name: int(name.rsplit("_v", 1)[1].split(".")[0]), reverse=True)


def version_path(job_id, name):
    if not re.fullmatch(r"resume_[a-z0-9_]+_\d{4}-\d{2}-\d{2}_v[1-9]\d*\.txt", name):
        raise ValueError("Choose a saved résumé version for this job.")
    return case_dir(job_id) / name


def build_resume(job_id, expected, decisions):
    posting, _, items, revision = tailoring_review(job_id)
    if revision != expected:
        raise ValueError("The suggestions changed. Review them before assembling a résumé.")
    content = tailoring.assemble(posting["resume"], items, decisions)
    intake.check_sensitive(content)
    return save_version(job_id, posting["job"], "resume", "txt", content)


def save_version(job_id, job, kind, suffix, content):
    versions = material_versions(job_id, kind, suffix)
    number = int(versions[0].rsplit("_v", 1)[1].split(".")[0]) + 1 if versions else 1
    parts = [re.sub(r"[^a-z0-9]+", "_", job[key].casefold()).strip("_")[:40] or key
             for key in ("company", "title")]
    day = datetime.now().date().isoformat()
    name = f"{kind}_{'_'.join(parts)}_{day}_v{number}.{suffix}"
    try:
        write_new(case_dir(job_id) / name, content)
    except FileExistsError as exc:
        raise ValueError("A version was saved concurrently. Review the versions and retry.") from exc
    return name


def approved_resume(job_id):
    receipt = case_dir(job_id) / "resume.approval.json"
    if not vault.exists(receipt):
        return None
    approval = read_json(receipt)
    content = vault.read(version_path(job_id, approval["version"]))
    if hashlib.sha256(content).hexdigest() != approval["sha256"]:
        raise ValueError("The approved résumé version failed its integrity check.")
    return approval, content.decode("utf-8")


def approve_resume(job_id, version, expected):
    path = version_path(job_id, version)
    content = vault.read(path)
    digest = hashlib.sha256(content).hexdigest()
    if digest != expected:
        raise ValueError("The résumé version changed. Review it before approving.")
    posting, settings, _, _ = tailoring_review(job_id)
    job, base = posting["job"], posting["resume"]
    previous = posting.get("match_score")
    conflicts = previous["conflicts"] if previous else []
    before = scoring.score(job, settings, ats.report(job, settings, base), conflicts)
    rows = ats.report(job, settings, content.decode("utf-8"))
    after = scoring.score(job, settings, rows, conflicts)
    approval = {"version": version, "sha256": digest, "at": datetime.now(timezone.utc).isoformat(),
                "before": before["total"], "after": after["total"], "score": after, "keywords": rows}
    vault.write(path.parent / "resume.approval.json", json.dumps(approval), replace=True)
    return approval


def resume_command(args):
    if args.command == "build-resume":
        raw = args.file.read_text(encoding="utf-8-sig") if args.file else sys.stdin.read()
        print(build_resume(args.id, args.revision, json.loads(raw)))
    elif args.command == "show-resume":
        if not args.version:
            print("\n".join(resume_versions(args.id)))
            return
        raw = vault.read(version_path(args.id, args.version))
        content = raw.decode("utf-8")
        print(terminal_text("\n".join([content, "", *tailoring.formatting(content),
                                      f"Review hash: {hashlib.sha256(raw).hexdigest()}"])))
    else:
        approval = approve_resume(args.id, args.version, args.revision)
        print(terminal_text("\n".join([
            f"Checkpoint B approved {approval['version']}. Match score {approval['before']} → {approval['after']}.",
            *score_lines(approval["score"]), *ats_lines(approval["keywords"]),
        ])))


def validate_company_source(source):
    if (not isinstance(source, dict) or source.keys() != {"url", "fact", "verified"}
            or not isinstance(source["url"], str) or not isinstance(source["fact"], str)
            or not source["fact"].strip() or len(source["fact"]) > 1000
            or type(source["verified"]) is not bool):
        raise ValueError("Company information needs a fact, HTTPS source URL, and a verification flag.")
    discovery.identity(source["url"])
    intake.check_sensitive(source["fact"])


def cover_context(job_id):
    selected = approved_resume(job_id)
    if not selected:
        raise ValueError("Approve a tailored résumé at Checkpoint B before drafting the cover letter.")
    receipt, _ = selected
    posting = read_json(case_dir(job_id) / "posting.json")
    reference = {"version": receipt["version"], "sha256": receipt["sha256"]}
    return posting["job"], receipt["keywords"], reference


def cover_path(job_id, version):
    if not re.fullmatch(r"cover_[a-z0-9_]+_\d{4}-\d{2}-\d{2}_v[1-9]\d*\.json", version):
        raise ValueError("Choose a saved cover letter version for this job.")
    return case_dir(job_id) / version


def cover_preview(job_id, version=""):
    job, rows, reference = cover_context(job_id)
    if version:
        raw = vault.read(cover_path(job_id, version))
        draft = json.loads(raw)
        if draft["resume"] != reference:
            raise ValueError("This letter belongs to an earlier résumé approval. Start a draft for the current résumé.")
        revision = hashlib.sha256(raw).hexdigest()
    else:
        body, source = cover.draft(job, rows, profile().get("cover_letter_tone", "professional"))
        draft = {"text": body, "source": source, "resume": reference}
        revision = ""
    return job, draft, cover.paragraph_map(draft["text"], rows), revision


def resume_reference_hash(reference):
    return hashlib.sha256(json.dumps(reference, sort_keys=True).encode()).hexdigest()


def save_cover(job_id, expected, text, source):
    job, _, reference = cover_context(job_id)
    if expected != resume_reference_hash(reference):
        raise ValueError("The approved résumé changed. Review a new cover letter draft.")
    text = text.strip()
    if not text or len(text) > 20000:
        raise ValueError("Enter 1 to 20,000 characters of cover letter text.")
    intake.check_sensitive(text)
    if source is not None:
        validate_company_source(source)
    return save_version(job_id, job, "cover", "json",
                        json.dumps({"resume": reference, "text": text, "source": source}, indent=2))


def approve_cover(job_id, version, expected):
    _, draft, paragraphs, revision = cover_preview(job_id, version)
    if revision != expected:
        raise ValueError("The cover letter version changed. Review it before approving.")
    if cover.PROMPT.search(draft["text"]):
        raise ValueError("Resolve the bracketed draft prompts before approving the cover letter.")
    if draft["source"] and not draft["source"]["verified"]:
        raise ValueError("Verify or remove the company source before approving the cover letter.")
    approval = {"version": version, "sha256": revision, "resume": draft["resume"],
                "at": datetime.now(timezone.utc).isoformat(), "paragraphs": paragraphs}
    vault.write(case_dir(job_id) / "cover.approval.json", json.dumps(approval), replace=True)
    return approval


def approved_cover(job_id):
    folder = case_dir(job_id)
    if not vault.exists(folder / "cover.approval.json"):
        return None
    approval = read_json(folder / "cover.approval.json")
    _, _, reference = cover_context(job_id)
    if approval["resume"] != reference:
        return None
    raw = vault.read(cover_path(job_id, approval["version"]))
    if hashlib.sha256(raw).hexdigest() != approval["sha256"]:
        raise ValueError("The approved cover letter failed its integrity check.")
    return approval, json.loads(raw)["text"]


def cover_paragraph_lines(paragraphs):
    for item in paragraphs:
        details = ", ".join(
            f"{row['priority']} {row['term']} · "
            + (f"résumé evidence: {row['evidence']}" if row["evidence"] else "verify support in the approved résumé")
            for row in item["requirements"]
        )
        yield f"Paragraph {item['paragraph']}: {details or 'No direct keyword match.'}"


def cover_command(args):
    if args.command == "approve-cover":
        approval = approve_cover(args.id, args.version, args.revision)
        print(f"Checkpoint C approved {approval['version']}.")
        return
    if args.command == "save-cover":
        text = args.file.read_text(encoding="utf-8-sig") if args.file else sys.stdin.read()
        source = None
        if args.source_url or args.source_fact:
            source = {"url": args.source_url, "fact": args.source_fact, "verified": args.verify_source}
        print(save_cover(args.id, args.revision, text, source))
        return
    _, draft, paragraphs, revision = cover_preview(args.id, args.version)
    source = draft["source"]
    lines = [draft["text"], "", f"Length: {cover.words(draft['text'])} words (target 250–350).",
             *cover_paragraph_lines(paragraphs)]
    if source:
        status = "Cited" if source["verified"] else "Unverified"
        lines.append(f"{status} company source: {source['fact']} · {source['url']}")
    else:
        lines.append("Company source unverified. Add a source before using company claims.")
    lines.extend(["", f"Résumé revision: {resume_reference_hash(draft['resume'])}"])
    if revision:
        lines.append(f"Review hash: {revision}")
    print(terminal_text("\n".join(lines)))


def require_approval(folder, stage, digest=None):
    path = stage_path(folder, stage)
    receipt = folder / f"{stage}.approval.json"
    digest = fingerprint(path) if digest is None else digest
    if not vault.exists(receipt) or read_json(receipt)["sha256"] != digest:
        raise ValueError(f"Review the {stage} record and run approve first.")


def material_reference(receipt):
    return {"version": receipt["version"], "sha256": receipt["sha256"]}


def current_materials(job_id):
    resume_approval = approved_resume(job_id)
    if not resume_approval:
        raise ValueError("Approve a tailored résumé at Checkpoint B before drafting the application.")
    letter = approved_cover(job_id)
    if not letter:
        raise ValueError("Approve a cover letter at Checkpoint C before drafting the application.")
    resume_receipt, resume_text = resume_approval
    cover_receipt, cover_text = letter
    references = {"resume": material_reference(resume_receipt), "cover": material_reference(cover_receipt)}
    if cover_receipt["resume"] != references["resume"]:
        raise ValueError("The approved résumé changed. Review the approved materials again.")
    return references, resume_text, cover_text, resume_receipt["keywords"]


def make_application(job, editor, materials):
    references, resume_text, cover_text, rows = materials
    if (not isinstance(editor, dict) or editor.keys() != {"url", "fields"}
            or not isinstance(editor["url"], str)):
        raise ValueError("Supply an application URL and a list of fields.")
    address = form_assist.destination(editor["url"].strip(), job["url"])
    fields = form_assist.rows(editor["fields"], confirmed_profile()["answers"], resume_text,
                              cover_text, rows, references)
    return {"url": address, "fields": fields, "materials": references, "editor": editor}


def save_application_fields(job_id, content, expected=None):
    folder = case_dir(job_id)
    path = folder / FORM_PACKAGE
    if vault.exists(folder / "application.completed.json"):
        raise ValueError("The recorded draft is closed.")
    raw = vault.read(path)
    if expected is not None and hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("The application changed. Open it again before editing.")
    previous = json.loads(raw)
    if content.lstrip().startswith(("{", "[")):
        editor = json.loads(content)
    else:
        editor = {"url": previous["url"],
                  "fields": [{"label": line.strip()} for line in content.splitlines() if line.strip()]}
    job = read_json(folder / "posting.json")["job"]
    package = make_application(job, editor, current_materials(job_id))
    vault.write(path, json.dumps(package, indent=2), replace=True)


def application_attachments(job_id, package):
    references = package["materials"]
    resume_raw = vault.read(version_path(job_id, references["resume"]["version"]))
    cover_raw = vault.read(cover_path(job_id, references["cover"]["version"]))
    for key, raw in (("resume", resume_raw), ("cover", cover_raw)):
        if hashlib.sha256(raw).hexdigest() != references[key]["sha256"]:
            raise ValueError("An attachment failed its integrity check. Review the approved materials.")
    return resume_raw.decode("utf-8"), json.loads(cover_raw)["text"]


def application_preview(job_id, package):
    job = read_json(case_dir(job_id) / "posting.json")["job"]
    resume_text, letter = application_attachments(job_id, package)
    yield f"# Checkpoint D · {job['title']} at {job['company']}"
    yield f"Destination: {package['url']}"
    yield ""
    yield "| Field | Category | Proposed answer | Source | Confidence | Review flag |"
    yield "| --- | --- | --- | --- | --- | --- |"
    for field in package["fields"]:
        cells = [field[key] for key in ("label", "category", "answer", "source", "confidence", "flag")]
        yield "| " + " | ".join(" ".join(cell.splitlines()).replace("|", r"\|") for cell in cells) + " |"
    yield f"\n## Résumé · {package['materials']['resume']['version']}\n{resume_text}"
    yield f"\n## Cover letter · {package['materials']['cover']['version']}\n{letter}"
    yield f"\nTo approve this preview, enter exactly: {form_assist.confirmation(job)}"


def show_application_fields(args):
    package = read_json(case_dir(args.id) / FORM_PACKAGE)
    print(terminal_text(json.dumps(package["editor"], indent=2, ensure_ascii=False)))


def application(job, terms, settings, resume_text, letter=None):
    evidence = list(dict.fromkeys(line for _, _, line in terms if line))
    lines = [
        f"# Application for {job['title']} at {job['company']}",
        "",
        f"Apply at {job['url']}",
        "",
        "## Tailored résumé working copy",
        "",
        "Lead with relevant evidence below and keep each claim accurate. "
        "Use exact posting terms where they describe your experience. "
        "Keep standard headings and use the employer's requested file format.",
        "",
        *[f"- {line}" for line in evidence],
        "",
        resume_text,
        "",
        "## Cover letter draft",
        "",
    ]
    if letter:
        approval, text = letter
        lines[-2] = "## Approved cover letter"
        lines.extend([f"Version: {approval['version']}", "", text])
    else:
        lines.extend([
            "Dear Hiring Team,",
            "",
            f"I'm applying for the {job['title']} role at {job['company']}. "
            "[Add one specific reason this role or team interests you.]",
            "",
            "[Use a relevant example below. Explain what you did, its verified "
            "outcome, and how it relates to a responsibility in the posting.]",
            "",
            *[f"- {line}" for line in evidence[:3]],
            "",
            "Thank you for your consideration. I'd welcome the opportunity to discuss "
            "how my experience could support your team.",
            "",
            "Best,",
            "[Your name]",
        ])
    lines.extend([
        "",
        "## Application fields",
        "",
    ])
    answers = {key.strip().casefold(): value for key, value in settings["answers"].items()}
    if not job["questions"]:
        lines.append("Open the application and add its fields below for review.")
    for question in job["questions"]:
        answer = answers.get(question.strip().casefold())
        lines.append(f"- **{question}** — {answer if answer else '[Answer manually]'}")
    lines.extend(["", "Confirm every answer and attachment before submitting. "
                  "Enter sensitive or optional demographic answers directly in the form.", ""])
    return "\n".join(lines)


def contact_searches(job):
    company, title = job["company"], job["title"]
    return (
        ("Employer public recruiting contact", google(f"{company} careers recruiting contact")),
        ("LinkedIn recruiter or hiring team", google(f"site:linkedin.com/in {company} recruiter {title}")),
    )


def outreach(job):
    company, title = job["company"], job["title"]
    return "\n".join([
        f"# Follow-up for {title} at {company}",
        "",
        "## Find and verify a contact",
        "",
        *[f"- {label}: {href}" for label, href in contact_searches(job)],
        "- Recipient name and current role: [Verify]",
        "- Public professional email or LinkedIn profile URL: [Add verified destination]",
        "- Source URL: [Add evidence the contact represents the company or role]",
        "- Channel and follow-up date: [Choose one channel and a date]",
        "",
        "## Email draft",
        "",
        f"Subject: Following up on my {title} application",
        "",
        "Hi [Name],",
        "",
        f"I applied for the {title} position at {company} on [date]. "
        "[Add one sentence connecting a verified accomplishment to the role.] "
        "If you're the right person to ask, I'd appreciate any information about next steps.",
        "",
        "Thanks,",
        "[Your name]",
        "",
        "## LinkedIn draft",
        "",
        f"Hi [Name], I applied for the {title} role at {company}. "
        "[Briefly mention a relevant accomplishment or why the team interests you.] "
        "I'd be glad to connect. Thanks, [Your name]",
        "",
    ])


def draft(args):
    folder = case_dir(args.id)
    require_approval(folder, "fit")
    posting = read_json(folder / "posting.json")
    job = posting["job"]
    if args.stage == "application":
        if "selection_revision" in posting:
            if vault.exists(stage_path(folder, "application")):
                raise ValueError("An application draft already exists.")
            editor = {"url": job["url"], "fields": [{"label": label} for label in job["questions"]]}
            package = make_application(job, editor, current_materials(args.id))
            write_new(folder / FORM_PACKAGE, json.dumps(package, indent=2))
            print(f"Application preview ready. Run 'show application {args.id}'.")
            return
        approved = approved_resume(args.id)
        if not approved and "selection_revision" in posting:
            raise ValueError("Approve a tailored résumé at Checkpoint B before drafting the application.")
        terms, text = posting["terms"], posting["resume"]
        if approved:
            receipt, text = approved
            terms = list(keywords(receipt["keywords"]))
        letter = approved_cover(args.id) if approved else None
        if not letter and "selection_revision" in posting:
            raise ValueError("Approve a cover letter at Checkpoint C before drafting the application.")
        if letter and letter[0]["resume"] != {"version": receipt["version"], "sha256": receipt["sha256"]}:
            raise ValueError("The approved résumé changed. Review the approved materials again.")
        content = application(job, terms, profile(), text, letter)
        if approved:
            content = f"Approved résumé version: {receipt['version']}\n\n{content}"
    else:
        require_approval(folder, "application")
        if not vault.exists(folder / "application.completed.json"):
            raise ValueError("Record the manually submitted application before drafting a follow-up.")
        content = outreach(job)
    path = folder / STAGES[args.stage]
    write_new(path, content)
    print(f"Draft ready. Run 'show {args.stage} {args.id}'.")


def record(args, *, note=None, expected_digest=None):
    folder = case_dir(args.id)
    stage = args.stage
    path = stage_path(folder, stage)
    if expected_digest is None:
        expected_digest = getattr(args, "revision", None)
    if stage != "fit":
        require_approval(folder, "fit")
    if stage == "outreach":
        require_approval(folder, "application")
        if not vault.exists(folder / "application.completed.json"):
            raise ValueError("Record the application submission first.")
    digest = fingerprint(path)
    if expected_digest is not None and expected_digest != digest:
        raise ValueError("The saved version changed. Open it again before reviewing.")
    if args.command == "approve":
        if vault.exists(folder / f"{stage}.completed.json"):
            raise ValueError("This action has already been recorded as completed.")
        receipt = folder / f"{stage}.approval.json"
    else:
        require_approval(folder, stage, digest)
        receipt = folder / f"{stage}.completed.json"
        if vault.exists(receipt):
            raise ValueError("This action has already been recorded as completed.")
    if path.name == FORM_PACKAGE and args.command == "approve":
        if expected_digest is None:
            raise ValueError("Include --revision with the review hash shown by 'show application'.")
        job = read_json(folder / "posting.json")["job"]
        package = read_json(path)
        if not package["fields"]:
            raise ValueError("Paste the employer’s fields before approving the application.")
        if package["materials"] != current_materials(args.id)[0]:
            raise ValueError("Approved attachments changed. Save the fields again and review the updated package.")
        application_attachments(args.id, package)
        confirmation = form_assist.confirmation(job)
        if note is None:
            note = input(f"Enter exactly: {confirmation}\n")
        if note.strip() != confirmation:
            raise ValueError("Enter the exact Checkpoint D confirmation shown in the package preview.")
    if path.name == FORM_PACKAGE and args.command == "complete":
        if read_json(path)["materials"] != current_materials(args.id)[0]:
            raise ValueError("Approved attachments changed. Review the package again before recording completion.")
    note = (input("Review or completion note: ") if note is None else note).strip()
    if not note:
        raise ValueError("Enter a review or completion note.")
    if fingerprint(path) != digest:
        raise ValueError("The record changed. Review the current version and try again.")
    entry = {"at": datetime.now(timezone.utc).isoformat(), "note": note, "sha256": digest}
    vault.write(receipt, json.dumps(entry, indent=2) + "\n", replace=args.command == "approve")
    action = "approval" if args.command == "approve" else "completion"
    print(f"{stage.capitalize()} {action} recorded.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, handler in (("init", init), ("discover", discover), ("rank", rank), ("ats", show_ats),
                          ("application-fields", show_application_fields),
                          ("tailor", show_tailoring),
                          ("prepare", prepare), ("draft", draft),
                          ("approve", record), ("complete", record),
                          ("show", show), ("import", import_content), ("intake", review_intake)):
        command = commands.add_parser(name)
        command.set_defaults(handler=handler)
        if name in {"ats", "tailor", "prepare", "draft", "approve", "complete", "application-fields"}:
            command.add_argument("id")
        if name in {"draft", "approve", "complete"}:
            stages = STAGES if name == "approve" else ("application", "outreach")
            command.add_argument("stage", choices=stages)
        if name == "approve":
            command.add_argument("--revision")
        if name in {"show", "import"}:
            targets = (*INPUTS, *STAGES) if name == "show" else (*INPUTS, "application", "outreach")
            command.add_argument("target", choices=targets)
            command.add_argument("id", nargs="?")
        if name == "import":
            command.add_argument("--file", type=Path)
        if name == "discover":
            command.add_argument("--refresh", action="store_true")
    confirmation = commands.add_parser("confirm-intake")
    confirmation.add_argument("revision")
    selection = commands.add_parser("select")
    selection.add_argument("id")
    selection.add_argument("revision")
    selection.add_argument("choice", choices=("shortlist", "skip"))
    selection.add_argument("--reason")
    selection.set_defaults(handler=select)
    for name in ("build-resume", "show-resume", "approve-resume"):
        command = commands.add_parser(name)
        command.add_argument("id")
        command.set_defaults(handler=resume_command)
        if name == "build-resume":
            command.add_argument("revision")
            command.add_argument("--file", type=Path)
        else:
            command.add_argument("version", nargs="?" if name == "show-resume" else None)
        if name == "approve-resume":
            command.add_argument("revision")
    for name in ("cover-letter", "save-cover", "approve-cover"):
        command = commands.add_parser(name)
        command.add_argument("id")
        command.set_defaults(handler=cover_command)
        if name == "cover-letter":
            command.add_argument("version", nargs="?", default="")
        if name == "approve-cover":
            command.add_argument("version")
        if name in {"save-cover", "approve-cover"}:
            command.add_argument("revision")
        if name == "save-cover":
            command.add_argument("--file", type=Path)
            command.add_argument("--source-url")
            command.add_argument("--source-fact")
            command.add_argument("--verify-source", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "confirm-intake":
            confirm_intake(args.revision)
            print("Intake confirmed.")
        else:
            args.handler(args)
    except (ValueError, OSError, KeyError, TypeError, EOFError) as exc:
        parser.exit(1, terminal_text(f"Error: {exc}\n"))


if __name__ == "__main__":
    main()
