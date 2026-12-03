"""Serve the encrypted job workflow in a local browser."""

import argparse
from contextlib import nullcontext, redirect_stdout
from hashlib import sha256
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import StringIO
import json
from pathlib import Path
import re
import secrets
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from urllib.parse import parse_qs, urlencode, urlsplit

import ats
import cover
import form_assist
import tailoring
import vault
import workflow


CSS = Path(__file__).with_name("web.css")
FONTS = {f"/fonts/{name}.woff2": CSS.parent / "fonts" / f"{name}.woff2"
         for name in ("manrope", "libre-baskerville", "jetbrains-mono")}
MAX_FORM_BYTES = 2 * 1024 * 1024
INPUT_LABELS = {"resume": "Résumé", "profile": "Search profile", "jobs": "Saved postings"}
STAGE_LABELS = {"fit": "Fit review", "application": "Application", "outreach": "Follow-up"}


def url(**params):
    return "/?" + urlencode(params)


def link(href, label, *, external=False):
    attrs = ' target="_blank" rel="noopener noreferrer"' if external else ""
    return f'<a href="{escape(href)}"{attrs}>{escape(label)}</a>'


def run_action(fn, *args, **kwargs):
    # The server handles one request at a time. CLI messages stay out of server logs.
    with redirect_stdout(StringIO()):
        return fn(*args, **kwargs)


def seed_demo():
    settings = dict(workflow.PROFILE, titles=["Cloud Security Engineer"], location="Chicago, IL",
                    companies=["Example Labs"], skills=["AWS", "Python", "incident response"],
                    answers={"City": "Chicago", "Email": "candidate@example.invalid"})
    job = dict(workflow.JOB, company="Example Labs", title="Cloud Security Engineer",
               url="https://example.invalid/careers/cloud-security", source="Synthetic demo",
               location="Chicago, IL", description="Required: AWS and incident response. Preferred: Python.",
               required=["AWS", "incident response"], preferred=["Python"],
               questions=["City", "Email", "Describe your incident response experience"])
    for target, content in (
        ("resume", "Jordan Example\nCloud Security Engineer\n"
         "Automated AWS security checks with Python.\nImproved incident response runbooks."),
        ("profile", json.dumps(settings, indent=2)),
        ("jobs", json.dumps([job], indent=2)),
    ):
        workflow.save_content(SimpleNamespace(target=target, id=None), content)
    workflow.confirm_intake(workflow.intake_preview()[1])


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *_args):
        pass

    @property
    def origin(self):
        return f"http://127.0.0.1:{self.server.server_port}"

    def respond(self, status, body="", *, content_type="text/html; charset=utf-8", location=None):
        payload = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; style-src 'self'; font-src 'self'; form-action 'self'; "
                         "frame-ancestors 'none'; base-uri 'none'")
        if location:
            self.send_header("Location", location)
        self.end_headers()
        self.wfile.write(payload)

    def valid_host(self):
        return self.headers.get_all("Host") == [urlsplit(self.origin).netloc]

    def form(self, action, fields, button, *, job_id="", target=""):
        return (
            '<form method="post" action="/">'
            f'<input type="hidden" name="token" value="{self.server.token}">'
            f'<input type="hidden" name="action" value="{escape(action)}">'
            f'<input type="hidden" name="id" value="{escape(job_id)}">'
            f'<input type="hidden" name="target" value="{escape(target)}">'
            f'{fields}<button type="submit">{escape(button)}</button></form>'
        )

    def text_form(self, target, content, *, job_id=""):
        label = INPUT_LABELS.get(target) or STAGE_LABELS[target]
        return self.form(
            "save",
            f'<label for="content">{label}</label><textarea id="content" name="content" '
            f'spellcheck="false" autocomplete="off" required>\n{escape(content)}</textarea>',
            "Save encrypted", target=target, job_id=job_id,
        )

    def note_form(self, action, stage, job_id, label, digest):
        note_id = f"{action}-{stage}"
        return self.form(
            action, f'<label for="{note_id}">Review or completion note</label>'
            f'<input id="{note_id}" name="note" type="text" maxlength="1000" '
            'autocomplete="off" required>'
            f'<input type="hidden" name="revision" value="{digest}">',
            label, job_id=job_id, target=stage,
        )

    def page(self, nav, title, content, *, status=200, message=""):
        destinations = (
            ("home", "Overview", "/"),
            ("resume", "Résumé", url(view="resume")),
            ("profile", "Search profile", url(view="profile")),
            ("intake", "Review intake", url(view="intake")),
            ("jobs", "Saved postings", url(view="jobs")),
            ("discover", "Discover", url(view="discover")),
            ("rank", "Shortlist", url(view="rank")),
        )
        navigation = "".join(
            f'<a href="{escape(href)}"{" aria-current=page" if nav == key else ""}>{label}</a>'
            for key, label, href in destinations
        )
        mode = '<p class="mode">Synthetic demo · erased when the server stops</p>' if self.server.demo else ""
        feedback = f'<p class="message" role="status">{escape(message)}</p>' if message else ""
        self.respond(status, f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · Job Workflow</title><link rel="stylesheet" href="/web.css"></head>
<body><header><div class="shell"><a class="brand" href="/">Job <span>Workflow</span></a>
<nav aria-label="Main navigation">{navigation}</nav></div></header>
<main class="shell">{mode}<h1>{escape(title)}</h1>{feedback}{content}</main></body></html>""")

    def overview(self):
        cards = (
            ("resume", "Prepare your inputs", "Add résumé text, search preferences, and saved job descriptions."),
            ("discover", "Discover openings", "Browse searches across job boards, Google, and employer sites."),
            ("rank", "Review your shortlist", "Compare résumé evidence, tailor your application, and prepare follow-up."),
        )
        content = "".join(
            f'<article><h2>{link(url(view=key), title)}</h2><p>{description}</p></article>'
            for key, title, description in cards
        )
        return f'<div class="cards">{content}</div><p>Your workflow records are encrypted under your Windows account.</p>'

    def discover(self):
        settings = workflow.confirmed_profile()
        jobs = "".join(
            f"<li>{link(job['url'], job['title'], external=True)}"
            f" · {escape(job['company'])} · {escape(job['location'])} · {escape(job['source'])}</li>"
            for job in workflow.discovered_jobs(settings)
        )
        sources = "".join(
            f"<li>{escape(source['company'])} · {escape(source['provider'])}</li>"
            for source in settings["job_sources"]
        )
        refresh = (
            "<h2>Approved boards</h2><ul>" + sources + "</ul>"
            + self.form("refresh-discovery", "", "Refresh approved boards")
            if sources else f'<p>Configure public boards in your {link(url(view="profile"), "search profile")}.</p>'
        )
        links = "".join(f"<li>{link(href, label, external=True)}</li>"
                        for label, href in workflow.search_links(settings))
        return (
            refresh + "<h2>Discovered postings</h2>"
            + (f"<ul>{jobs}</ul>" if jobs else "<p>No postings passed the current filters.</p>")
            + "<h2>Manual searches</h2>"
            + "<p>Open a search, verify the posting, then add it to Saved postings.</p>"
            + f"<ul>{links}</ul>"
        )

    def shortlist(self):
        settings = workflow.confirmed_profile()
        rows = []
        for review in workflow.shortlist(settings, workflow.resume()):
            job, score = review["job"], review["score"]
            job_id = job["job_id"]
            gap = escape(next(iter(score["gaps"]), "None flagged"))
            state = workflow.decision(review)["state"]
            rows.append(f'<tr><td>{link(url(view="case", id=job_id), job["title"])}'
                        f'<span class="secondary">{escape(job["company"])} · '
                        f'{link(job["url"], "Posting", external=True)}</span></td>'
                        f'<td>{escape(job["location"])}</td>'
                        f'<td><details><summary>{score["total"]}/100 · {score["band"]} · '
                        f'{score["confidence"]} confidence</summary>{self.score_details(score)}</details></td>'
                        f'<td>{gap}</td><td>{state}</td></tr>')
        if not rows:
            return f'<p>No matches. Check your {link(url(view="jobs"), "saved postings")} and exclusions.</p>'
        return ('<p>Open a role to shortlist it or record why you skipped it.</p>'
                '<div class="table-wrap"><table><thead><tr><th scope="col">Role</th>'
                '<th scope="col">Location</th><th scope="col">Score</th>'
                '<th scope="col">Top gap</th><th scope="col">Checkpoint A</th></tr></thead><tbody>'
                + "".join(rows) + "</tbody></table></div>")

    def case(self, job_id, stage):
        folder = workflow.case_dir(job_id)
        report_link = link(url(view="ats", id=job_id), "ATS keyword report")
        if not vault.exists(folder / workflow.STAGES["fit"]):
            review = workflow.review_job(job_id, workflow.confirmed_profile(), workflow.resume())
            job, score = review["job"], review["score"]
            content = f'<p>{escape(job["company"])} · {link(job["url"].strip(), "View posting", external=True)}</p>'
            state = workflow.decision(review)
            content += (f'<p>{report_link}</p><h2>Checkpoint A · Select job</h2>'
                        f'<p>{score["total"]}/100 · {score["band"]} · {score["confidence"]} confidence</p>'
                        + self.score_details(score))
            if state["state"] == "Shortlisted":
                content += '<p class="state">Shortlisted.</p>' + self.form(
                    "prepare", "", "Prepare fit review", job_id=job_id)
            elif state["state"] == "Skipped":
                content += f'<p class="state">Skipped · {escape(state["reason"])}</p>'
            else:
                revision = f'<input type="hidden" name="revision" value="{review["revision"]}">'
                content += self.form("select-job", revision, "Shortlist job", target="shortlist", job_id=job_id)
                content += self.form(
                    "select-job", revision + '<label for="skip-reason">Skip reason</label>'
                    '<input id="skip-reason" name="reason" type="text" required maxlength="1000">',
                    "Skip job", target="skip", job_id=job_id)
            return job["title"], content

        job = workflow.read_json(folder / "posting.json")["job"]
        workflow.job_key(job["url"])
        tabs = "".join(f'<li>{link(url(view="case", id=job_id, stage=key), label)}</li>'
                       for key, label in STAGE_LABELS.items())
        tabs += f'<li>{link(url(view="tailor", id=job_id), "Tailor résumé")}</li>'
        tabs += f'<li>{link(url(view="cover", id=job_id), "Cover letter")}</li>'
        details = (f'<p>{escape(job["company"])} · {link(job["url"].strip(), "View posting", external=True)}</p>'
                   f'<p>{report_link}</p><ul class="tabs">{tabs}</ul><section><h2>{STAGE_LABELS[stage]}</h2>')
        path = workflow.stage_path(folder, stage)
        if not vault.exists(path):
            if stage == "outreach" and not vault.exists(folder / "application.completed.json"):
                return job["title"], details + "<p>Record the submitted application to unlock follow-up.</p></section>"
            if not self.approved(folder, "fit"):
                return job["title"], details + "<p>Approve the fit review to unlock this draft.</p></section>"
            if stage == "application" and "selection_revision" in workflow.read_json(folder / "posting.json"):
                if not workflow.approved_resume(job_id):
                    tailor_link = link(url(view="tailor", id=job_id), "Tailor résumé")
                    return job["title"], details + f"<p>Approve a résumé at Checkpoint B. {tailor_link}</p></section>"
                if not workflow.approved_cover(job_id):
                    cover_link = link(url(view="cover", id=job_id), "Cover letter")
                    return job["title"], details + f"<p>Approve a cover letter at Checkpoint C. {cover_link}</p></section>"
            return job["title"], details + self.form("draft", "", "Generate draft", job_id=job_id, target=stage) + "</section>"

        raw = vault.read(path)
        digest = sha256(raw).hexdigest()
        text = raw.decode("utf-8")
        approved = self.approved(folder, stage, digest)
        completed = vault.exists(folder / f"{stage}.completed.json")
        if path.name == workflow.FORM_PACKAGE:
            details += self.application_page(job_id, job, json.loads(raw), digest, approved, completed)
            return job["title"], details + "</section>"
        if stage == "outreach":
            searches = "".join(f"<li>{link(href, label, external=True)}</li>"
                               for label, href in workflow.contact_searches(job))
            details += f"<ul>{searches}</ul>"
        if stage == "fit" or completed:
            details += f"<pre>{escape(text)}</pre>"
        else:
            details += self.text_form(stage, text, job_id=job_id)
            details += "<p>Save your edits before approving the saved version.</p>"
        if completed:
            details += '<p class="state">Completion recorded.</p>'
        elif approved:
            details += '<p class="state">Current version approved.</p>'
            if stage != "fit":
                guidance = ("Submit the reviewed materials on the employer site first."
                            if stage == "application" else "Send the reviewed message yourself first.")
                details += f"<p>{guidance}</p>" + self.note_form(
                    "complete", stage, job_id, "Record completion", digest)
        else:
            details += self.note_form("approve", stage, job_id, "Approve saved version", digest)
        return job["title"], details + "</section>"

    def application_page(self, job_id, job, package, digest, approved, completed):
        address = link(package["url"], package["url"], external=True)
        content = f"<h2>Checkpoint D · Final application review</h2><p>Destination · {address}</p>"
        headers = ("Field", "Category", "Proposed answer", "Source", "Confidence", "Review flag")
        keys = ("label", "category", "answer", "source", "confidence", "flag")
        header = "".join(f'<th scope="col">{label}</th>' for label in headers)
        rows = "".join(
            "<tr>" + "".join(f"<td>{escape(row[key] or '—')}</td>" for key in keys) + "</tr>"
            for row in package["fields"]
        )
        content += (f'<div class="table-wrap"><table><thead><tr>{header}</tr></thead>'
                    f"<tbody>{rows}</tbody></table></div>")
        resume, letter = workflow.application_attachments(job_id, package)
        for key, label, text in (("resume", "Résumé", resume), ("cover", "Cover letter", letter)):
            version = escape(package["materials"][key]["version"])
            content += f"<details><summary>{label} · {version}</summary><pre>{escape(text)}</pre></details>"
        if completed:
            return content + '<p class="state">Completion recorded.</p>'
        reference_changed = workflow.current_materials(job_id)[0] != package["materials"]
        if reference_changed:
            content += "<p>Approved attachments changed. Save the fields again to refresh the package.</p>"
        editor = escape(json.dumps(package["editor"], indent=2, ensure_ascii=False))
        content += '<p>Paste one field label per line or edit the JSON to change the URL and proposed answers.</p>'
        content += self.form(
            "save-application-fields", f'<input type="hidden" name="revision" value="{digest}">'
            '<label for="application-fields">Application fields</label>'
            f'<textarea id="application-fields" name="content" required>\n{editor}</textarea>',
            "Save fields", job_id=job_id,
        )
        if reference_changed:
            return content
        if approved:
            return (content + '<p class="state">Current version approved.</p>'
                    + "<p>Enter user-only answers and submit on the employer website yourself.</p>"
                    + self.note_form("complete", "application", job_id, "Record completion", digest))
        if not package["fields"]:
            return content + "<p>Paste the employer’s fields to enable final review.</p>"
        phrase = escape(form_assist.confirmation(job))
        return content + self.form(
            "approve", f'<input type="hidden" name="revision" value="{digest}">'
            f'<p>Enter exactly <strong>{phrase}</strong></p>'
            '<label for="confirm-application">Confirmation</label>'
            '<input id="confirm-application" name="note" type="text" required maxlength="1000" autocomplete="off">',
            "Confirm reviewed package", target="application", job_id=job_id,
        )

    @staticmethod
    def score_details(score):
        lines = list(workflow.score_lines(score))[1:]
        return "<ul>" + "".join(f"<li>{escape(line.lstrip(' -'))}</li>" for line in lines) + "</ul>"

    def tailor_page(self, job_id, version):
        posting, _, items, revision = workflow.tailoring_review(job_id)
        job = posting["job"]
        case = link(url(view="case", id=job_id), job["title"])
        content = f"<p>{case} · {escape(job['company'])}</p>"
        versions = workflow.resume_versions(job_id)
        if versions:
            version_links = "".join(
                f'<li>{link(url(view="tailor", id=job_id, version=name), name)}</li>' for name in versions
            )
            content += f"<h2>Saved versions</h2><ul>{version_links}</ul>"
        if version:
            raw = vault.read(workflow.version_path(job_id, version))
            text = raw.decode("utf-8")
            checks = "".join(f"<li>{escape(check)}</li>" for check in tailoring.formatting(text))
            content += f"<h2>{escape(version)}</h2><pre>{escape(text)}</pre><h2>Formatting checks</h2><ul>{checks}</ul>"
            approval = workflow.approved_resume(job_id)
            if approval and approval[0]["version"] == version:
                result = approval[0]
                changes = "".join(f"<li>{escape(row['term'])} · {escape(row['status'])}</li>"
                                  for row in result["keywords"])
                content += (f'<p class="state">Approved · Match score {result["before"]} → {result["after"]}</p>'
                            + self.score_details(result["score"]) + f'<h2>Keyword recheck</h2><ul>{changes}</ul>')
            else:
                digest = sha256(raw).hexdigest()
                content += self.form(
                    "approve-resume", f'<input type="hidden" name="revision" value="{digest}">',
                    "Approve this résumé", target=version, job_id=job_id)
        fields = [f'<input type="hidden" name="revision" value="{revision}">']
        for item in items:
            key = item["id"]
            keywords = escape(", ".join(item["keywords"]))
            before = escape(item["before"])
            after = escape(item["after"] or "Supply verified wording.")
            accept = "" if item["edit_only"] else '<option value="accept">Accept</option>'
            fields.append(
                f'<fieldset><legend>{escape(item["kind"])}</legend>'
                f"<p>{escape(item['reason'])} Keywords · {keywords}</p>"
                f"<p>Before</p><pre>{before}</pre><p>After</p><pre>{after}</pre>"
                f'<label for="choice-{key}">Decision</label>'
                f'<select id="choice-{key}" name="choice-{key}" required>'
                f'<option value="">Choose a decision</option>{accept}'
                '<option value="edit">Edit</option><option value="reject">Reject</option></select>'
                f'<label for="edit-{key}">Replacement if editing</label>'
                f'<textarea class="suggestion-edit" id="edit-{key}" name="edit-{key}" maxlength="4000">'
                f'\n{escape(item["after"] or item["before"])}</textarea></fieldset>'
            )
        if not items:
            content += "<p>No evidence-backed changes were proposed. You can save the base text as a version for review.</p>"
        return content + "<h2>Suggestions</h2>" + self.form(
            "build-resume", "".join(fields), "Save résumé version", job_id=job_id)

    def ats_page(self, job_id):
        job, rows = workflow.ats_report(job_id)
        back = link(url(view="case", id=job_id), job["title"])
        context = f"<p>{back} · {escape(job['company'])}</p>"
        if not rows:
            return context + "<p>No keywords identified. Add verified required and preferred terms to the posting.</p>"
        headings = ("Keyword", "Priority", "Frequency", "Placement", "Classification", "Evidence and explanation")
        header = "".join(f'<th scope="col">{heading}</th>' for heading in headings)
        cells = []
        for row in rows:
            values = (row["term"], row["priority"], str(row["frequency"]), ats.placement_text(row),
                      row["status"], " ".join(filter(None, (row["evidence"], row["explanation"]))))
            cells.append("<tr>" + "".join(f"<td>{escape(value)}</td>" for value in values) + "</tr>")
        return (context + f'<div class="table-wrap"><table><thead><tr>{header}</tr></thead><tbody>'
                + "".join(cells) + "</tbody></table></div>")

    def cover_page(self, job_id, version):
        job, draft, paragraphs, revision = workflow.cover_preview(job_id, version)
        text = draft["text"]
        source = draft["source"] or {"fact": "", "url": "", "verified": False}
        case = link(url(view="case", id=job_id), job["title"])
        content = (f"<p>{case} · {escape(job['company'])}</p>"
                   f"<p>Résumé version · {escape(draft['resume']['version'])}</p>")
        versions = workflow.material_versions(job_id, "cover", "json")
        if versions:
            version_links = "".join(
                f'<li>{link(url(view="cover", id=job_id, version=name), name)}</li>' for name in versions
            )
            content += f"<h2>Saved versions</h2><ul>{version_links}</ul>"
        count = cover.words(text)
        content += f"<p>{count} words · target 250–350</p>"
        if source["verified"]:
            content += f'<p>Cited source · {link(source["url"], source["fact"], external=True)}</p>'
        else:
            content += "<p>Company source unverified. Verify company details before using them.</p>"
        rows = "".join(f"<li>{escape(line)}</li>" for line in workflow.cover_paragraph_lines(paragraphs))
        content += f"<h2>Paragraph-to-requirement summary</h2><ol>{rows}</ol>"
        if version:
            content += f"<h2>{escape(version)}</h2><pre>{escape(text)}</pre>"
            approved = workflow.approved_cover(job_id)
            if approved and approved[0]["version"] == version:
                content += '<p class="state">Current version approved at Checkpoint C.</p>'
            else:
                content += "<p>Verify that each applicant claim is supported by the approved résumé.</p>"
                content += self.form("approve-cover",
                                     f'<input type="hidden" name="revision" value="{revision}">',
                                     "Approve this cover letter", target=version, job_id=job_id)
        resume_revision = workflow.resume_reference_hash(draft["resume"])
        checked = " checked" if source["verified"] else ""
        fields = (
            f'<input type="hidden" name="revision" value="{resume_revision}">'
            '<label for="letter">Cover letter text</label>'
            f'<textarea id="letter" name="content" maxlength="20000" required>\n{escape(text)}</textarea>'
            '<label for="source-fact">Company fact (optional)</label>'
            f'<input type="text" id="source-fact" name="source-fact" maxlength="1000" value="{escape(source["fact"])}">'
            '<label for="source-url">HTTPS source URL</label>'
            f'<input type="text" id="source-url" name="source-url" value="{escape(source["url"])}">'
            f'<label><input type="checkbox" name="source-verified" value="yes"{checked}> Company source verified</label>'
        )
        return content + self.form("save-cover", fields, "Save cover letter version", job_id=job_id)

    @staticmethod
    def approved(folder, stage, digest=None):
        if not vault.exists(folder / f"{stage}.approval.json"):
            return False
        if digest is None:
            digest = workflow.fingerprint(workflow.stage_path(folder, stage))
        return workflow.read_json(folder / f"{stage}.approval.json")["sha256"] == digest

    def do_GET(self):
        if not self.valid_host():
            return self.respond(403, "Forbidden", content_type="text/plain")
        if self.path == "/web.css":
            return self.respond(200, CSS.read_text(encoding="utf-8"), content_type="text/css; charset=utf-8")
        if self.path in FONTS:
            return self.respond(200, FONTS[self.path].read_bytes(), content_type="font/woff2")
        path, _, query = self.path.partition("?")
        if path != "/":
            return self.respond(404, "Not found", content_type="text/plain")
        params = parse_qs(query)
        view = params.get("view", ["home"])[0]
        message = "Saved." if params.get("saved") == ["1"] else ""
        skipped = params.get("skipped", [""])[0]
        if view == "discover" and re.fullmatch(r"[0-9]{1,8}", skipped):
            message = f"Boards refreshed. Skipped {skipped} malformed or flagged postings."
        try:
            if view == "cover":
                title = "Checkpoint C · Cover letter"
                content = self.cover_page(params.get("id", [""])[0], params.get("version", [""])[0])
            elif view == "tailor":
                title = "Checkpoint B · Tailor résumé"
                content = self.tailor_page(params.get("id", [""])[0], params.get("version", [""])[0])
            elif view == "ats":
                title = "ATS keyword report"
                content = self.ats_page(params.get("id", [""])[0])
            elif view == "case":
                stage = params.get("stage", ["fit"])[0]
                if stage not in STAGE_LABELS:
                    raise ValueError("Choose a valid stage.")
                title, content = self.case(params.get("id", [""])[0], stage)
            elif view == "intake":
                title = "Review intake"
                settings, revision = workflow.intake_preview()
                status = ("Current intake confirmed." if workflow.intake_confirmed(revision)
                          else "Review the extracted résumé and correct any missing or misclassified details.")
                content = (
                    f'<p>{status} Edit the {link(url(view="profile"), "search profile")} to make corrections.</p>'
                    f'<pre>{escape(json.dumps(settings, indent=2, ensure_ascii=False))}</pre>'
                    + self.form("confirm-intake", f'<input type="hidden" name="revision" value="{revision}">',
                                "Confirm reviewed intake")
                )
            elif view == "resume":
                title = INPUT_LABELS[view]
                if vault.exists(workflow.LOCAL / workflow.BASE) or vault.read(
                    workflow.LOCAL / workflow.INPUTS["resume"]
                ).strip():
                    content = f'<p>Read-only base résumé.</p><pre>{escape(workflow.resume())}</pre>'
                else:
                    content = (
                        '<p>Paste résumé text with sensitive identifiers and credentials removed. '
                        'Use the CLI to import Word or PDF files.</p>' + self.text_form(view, "")
                    )
            elif view in INPUT_LABELS:
                title = INPUT_LABELS[view]
                text = vault.read(workflow.LOCAL / workflow.INPUTS[view]).decode("utf-8")
                if view == "profile":
                    settings = workflow.profile()
                    settings.pop("_confirmation", None)
                    if vault.exists(workflow.LOCAL / workflow.BASE) or vault.read(
                        workflow.LOCAL / workflow.INPUTS["resume"]
                    ).strip():
                        settings, _ = workflow.intake_preview()
                    text = json.dumps(settings, indent=2, ensure_ascii=False)
                content = self.text_form(view, text)
                if view in {"profile", "jobs"}:
                    content = "<p>Edit the JSON and save it to the encrypted vault.</p>" + content
            else:
                pages = {"home": ("Your job search", self.overview),
                         "discover": ("Discover openings", self.discover),
                         "rank": ("Shortlist", self.shortlist)}
                if view not in pages:
                    return self.page("", "Page not found", "", status=404)
                title, render = pages[view]
                content = render()
            self.page(view, title, content, message=message)
        except (ValueError, OSError, KeyError, TypeError) as exc:
            self.page(view, "Could not open this page", "", status=400, message=str(exc))

    def do_POST(self):
        if len(self.headers.get_all("Content-Length", [])) != 1 or "Transfer-Encoding" in self.headers:
            return self.respond(400, "Invalid request length", content_type="text/plain")
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_FORM_BYTES:
                return self.respond(413, "Form is empty or too large", content_type="text/plain")
            body = self.rfile.read(size)
            if len(body) != size:
                return self.respond(400, "Incomplete form", content_type="text/plain")
            if (not self.valid_host() or self.headers.get_all("Origin") != [self.origin]
                    or self.path != "/"):
                return self.respond(403, "Forbidden", content_type="text/plain")
            if self.headers.get_content_type() != "application/x-www-form-urlencoded":
                return self.respond(415, "Unsupported form type", content_type="text/plain")
            fields = parse_qs(body.decode("utf-8"), keep_blank_values=True,
                              max_num_fields=32)
            token = fields.get("token", [""])[0]
            if not token.isascii() or not secrets.compare_digest(token, self.server.token):
                return self.respond(403, "Forbidden", content_type="text/plain")
            destination = self.mutate({key: values[0] for key, values in fields.items()})
            self.respond(303, location=destination)
        except (ValueError, OSError, KeyError, TypeError) as exc:
            self.page("", "Could not save this change", '<p>Use Back to return to the form.</p>',
                      status=400, message=str(exc))

    def mutate(self, fields):
        action, target, job_id = fields["action"], fields["target"], fields["id"]
        args = SimpleNamespace(id=job_id, target=target, stage=target, command=action)
        if action == "confirm-intake" and not target and not job_id:
            workflow.confirm_intake(fields["revision"])
            return url(view="intake", saved=1)
        if action == "refresh-discovery" and not target and not job_id:
            skipped = workflow.refresh_sources(workflow.confirmed_profile())
            return url(view="discover", skipped=skipped)
        if action == "save" and target in INPUT_LABELS and not job_id:
            workflow.save_content(args, fields["content"].replace("\r\n", "\n"))
            return url(view=target, saved=1)
        workflow.case_dir(job_id)
        if action == "save-application-fields" and not target:
            workflow.save_application_fields(job_id, fields["content"].replace("\r\n", "\n"), fields["revision"])
            return url(view="case", id=job_id, stage="application", saved=1)
        if action == "build-resume" and not target:
            decisions = {key.removeprefix("choice-"): {"choice": value,
                         "text": fields.get(f"edit-{key.removeprefix('choice-')}", "").replace("\r\n", "\n")}
                         for key, value in fields.items() if key.startswith("choice-")}
            version = workflow.build_resume(job_id, fields["revision"], decisions)
            return url(view="tailor", id=job_id, version=version, saved=1)
        if action == "approve-resume" and target:
            workflow.approve_resume(job_id, target, fields["revision"])
            return url(view="tailor", id=job_id, version=target, saved=1)
        if action == "save-cover" and not target:
            fact, source_url = fields.get("source-fact", "").strip(), fields.get("source-url", "").strip()
            source = ({"fact": fact, "url": source_url, "verified": fields.get("source-verified") == "yes"}
                      if fact or source_url else None)
            version = workflow.save_cover(job_id, fields["revision"], fields["content"].replace("\r\n", "\n"), source)
            return url(view="cover", id=job_id, version=version, saved=1)
        if action == "approve-cover" and target:
            workflow.approve_cover(job_id, target, fields["revision"])
            return url(view="cover", id=job_id, version=target, saved=1)
        if action == "select-job" and target in {"shortlist", "skip"}:
            args.choice = target
            args.revision = fields["revision"]
            run_action(workflow.select, args, reason=fields.get("reason", ""))
            target = "fit"
        elif action == "prepare" and not target:
            run_action(workflow.prepare, args)
            target = "fit"
        elif action == "save" and target in {"application", "outreach"}:
            workflow.save_content(args, fields["content"].replace("\r\n", "\n"))
        elif action == "draft" and target in {"application", "outreach"}:
            run_action(workflow.draft, args)
        elif ((action == "approve" and target in STAGE_LABELS)
              or (action == "complete" and target in {"application", "outreach"})):
            note = fields["note"]
            if len(note) > 1000:
                raise ValueError("Keep the note to 1,000 characters.")
            run_action(workflow.record, args, note=note, expected_digest=fields["revision"])
        else:
            raise ValueError("Invalid workflow action.")
        return url(view="case", id=job_id, stage=target, saved=1)


def make_server(port, demo):
    server = HTTPServer(("127.0.0.1", port), Handler)
    server.token = secrets.token_urlsafe(32)
    server.demo = demo
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--demo", action="store_true", help="Use an isolated synthetic vault.")
    args = parser.parse_args()
    try:
        with TemporaryDirectory(prefix="job-workflow-demo-") if args.demo else nullcontext() as temp:
            if temp:
                workflow.LOCAL = Path(temp) / "local"
            run_action(workflow.init, None)
            if args.demo:
                seed_demo()
            with make_server(args.port, args.demo) as server:
                print(f"Open http://127.0.0.1:{server.server_port}/ in your browser.", flush=True)
                server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, OverflowError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
