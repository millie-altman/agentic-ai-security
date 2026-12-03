from html import unescape
import http.client
import json
import os
from pathlib import Path
import re
import tempfile
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

import web
import workflow


@unittest.skipUnless(os.name == "nt", "Windows DPAPI required")
class WebWorkflowTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        local = patch.object(workflow, "LOCAL", Path(temp.name) / "local")
        local.start()
        self.addCleanup(local.stop)
        web.run_action(workflow.init, None)
        web.seed_demo()
        self.server = web.make_server(0, demo=True)
        self.addCleanup(self.server.server_close)
        thread = Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.origin = f"http://127.0.0.1:{self.server.server_port}"

    def request(self, method, path, *, fields=None, headers=None, binary=False):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            conn.request(method, path, urlencode(fields) if fields else None, headers or {})
            response = conn.getresponse()
            body = response.read()
            return response.status, dict(response.getheaders()), body if binary else body.decode("utf-8")
        finally:
            conn.close()

    def submit(self, action, target="", job_id="", *, origin=None, token=None, **extra):
        fields = {"token": self.server.token if token is None else token,
                  "action": action, "target": target, "id": job_id, **extra}
        return self.request("POST", "/", fields=fields, headers={
            "Origin": self.origin if origin is None else origin,
            "Content-Type": "application/x-www-form-urlencoded",
        })

    def follow(self, response):
        self.assertEqual(response[0], 303, response[2])
        status, _, body = self.request("GET", response[1]["Location"])
        self.assertEqual(status, 200, body)
        return body

    def revision(self, html):
        return re.search(r'name="revision" value="([0-9a-f]{64})"', html)[1]

    def test_demo_application_and_outreach(self):
        status, headers, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("Synthetic demo", body)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertIn("font-src 'self'", headers["Content-Security-Policy"])
        css = self.request("GET", "/web.css")[2]
        for font in ("manrope", "libre-baskerville", "jetbrains-mono"):
            path = f"/fonts/{font}.woff2"
            self.assertIn(path, css)
            font_status, font_headers, font_body = self.request("GET", path, binary=True)
            self.assertEqual(font_status, 200)
            self.assertEqual(font_headers["Content-Type"], "font/woff2")
            self.assertTrue(font_body.startswith(b"wOF2"))
        self.assertIn("LinkedIn Jobs", self.request("GET", "/?view=discover")[2])
        rank = self.request("GET", "/?view=rank")[2]
        href = unescape(re.search(r'href="([^"]*view=case[^"]*)"', rank)[1])
        job_id = re.search(r"id=([0-9a-f]{12})", href)[1]
        case = self.request("GET", href)[2]
        self.assertIn("Checkpoint A", case)
        self.assertIn("Required skills", case)
        self.assertEqual(self.submit("prepare", job_id=job_id)[0], 400)
        revision = self.revision(case)
        self.assertEqual(self.submit("select-job", "skip", job_id, revision=revision)[0], 400)
        selected = self.follow(self.submit("select-job", "shortlist", job_id, revision=revision))
        self.assertIn("Prepare fit review", selected)
        ats_href = unescape(re.search(r'href="([^"]*view=ats[^"]*)"', case)[1])
        ats_status, _, ats_report = self.request("GET", ats_href)
        self.assertEqual(ats_status, 200)
        self.assertIn("<td>Incident response</td>", ats_report)
        self.assertIn("<td>Present</td>", ats_report)
        fit = self.follow(self.submit("prepare", job_id=job_id))
        self.assertEqual(self.request("GET", ats_href)[2], ats_report)
        self.assertIn("incident response", fit)
        self.assertEqual(self.submit("draft", "application", job_id)[0], 400)
        self.follow(self.submit("approve", "fit", job_id, note="Reviewed",
                                revision=self.revision(fit)))
        self.assertEqual(self.submit("draft", "application", job_id)[0], 400)
        tailoring = self.request("GET", f"/?view=tailor&id={job_id}")[2]
        self.assertIn("Checkpoint B", tailoring)
        saved = self.follow(self.submit("build-resume", job_id=job_id,
                                        revision=self.revision(tailoring)))
        version = re.search(r"resume_[a-z0-9_]+_\d{4}-\d{2}-\d{2}_v1\.txt", saved)[0]
        self.assertEqual(self.submit("approve-resume", version, job_id, revision="0" * 64)[0], 400)
        approved_resume = self.follow(self.submit("approve-resume", version, job_id,
                                                  revision=self.revision(saved)))
        self.assertIn("Match score", approved_resume)
        self.assertIn("Keyword recheck", approved_resume)
        self.assertEqual(self.submit("draft", "application", job_id)[0], 400)
        letter = self.request("GET", f"/?view=cover&id={job_id}")[2]
        self.assertIn("Paragraph-to-requirement summary", letter)
        revision = self.revision(letter)
        unresolved = self.follow(self.submit("save-cover", job_id=job_id, revision=revision,
                                             content="Hello. [Add a verified example.]"))
        filename = re.search(r"cover_[a-z0-9_]+_\d{4}-\d{2}-\d{2}_v1\.json", unresolved)[0]
        self.assertEqual(self.submit("approve-cover", filename, job_id,
                                     revision=self.revision(unresolved))[0], 400)
        saved_letter = self.follow(self.submit(
            "save-cover", job_id=job_id, revision=revision, content="My résumé describes AWS security checks.",
            **{"source-fact": "The posting asks for AWS", "source-url": "https://example.invalid/job",
               "source-verified": "yes"}))
        filename = re.search(r"cover_[a-z0-9_]+_\d{4}-\d{2}-\d{2}_v2\.json", saved_letter)[0]
        self.assertIn("Cited source", saved_letter)
        approved_letter = self.follow(self.submit("approve-cover", filename, job_id,
                                                  revision=self.revision(saved_letter)))
        self.assertIn("approved at Checkpoint C", approved_letter)
        draft = self.follow(self.submit("draft", "application", job_id))
        self.assertIn(version, draft)
        self.assertIn(filename, draft)
        self.assertIn("candidate@example.invalid", draft)
        stale = self.revision(draft)
        self.assertIn("Checkpoint D", draft)
        content = json.dumps({"url": "https://example.invalid/careers/cloud-security/apply",
                              "fields": [{"label": "Describe your experience",
                                          "answer": "Reviewed draft <script>alert(1)</script>"},
                                         {"label": "Work authorization"}]})
        edited = self.follow(self.submit("save-application-fields", job_id=job_id,
                                         revision=stale, content=content))
        self.assertIn("&lt;script&gt;", edited)
        self.assertNotIn("<script>", edited)
        self.assertIn("User-only", edited)
        phrase = "Submit this application to Example Labs for Cloud Security Engineer."
        self.assertEqual(self.submit("approve", "application", job_id,
                                     note=phrase, revision=stale)[0], 400)
        approved = self.follow(self.submit("approve", "application", job_id,
                                          note=phrase, revision=self.revision(edited)))
        self.assertIn("Current version approved", approved)
        self.assertEqual(self.submit("draft", "outreach", job_id)[0], 400)
        self.follow(self.submit("complete", "application", job_id, note="Submitted manually",
                                revision=self.revision(approved)))
        outreach = self.follow(self.submit("draft", "outreach", job_id))
        self.assertIn("LinkedIn recruiter or hiring team</a>", outreach)
        outreach_approved = self.follow(self.submit("approve", "outreach", job_id,
                                                    note="Reviewed", revision=self.revision(outreach)))
        completed = self.follow(self.submit("complete", "outreach", job_id, note="Sent manually",
                                            revision=self.revision(outreach_approved)))
        self.assertIn("Completion recorded", completed)
        for record in workflow.LOCAL.rglob("*.dpapi"):
            self.assertNotIn(b"candidate@example.invalid", record.read_bytes())

    def test_origin_host_and_csrf_checks(self):
        self.assertEqual(self.request("GET", "/", headers={"Host": "other.example"})[0], 403)
        self.assertEqual(self.submit("save", "resume", origin="https://other.example",
                                     content="Rejected")[0], 403)
        self.assertEqual(self.submit("save", "resume", token="wrong", content="Rejected")[0], 403)
        self.assertIn("Jordan Example", self.request("GET", "/?view=resume")[2])
        rejected = self.submit("save", "resume", content="Updated synthetic résumé")
        self.assertEqual(rejected[0], 400)
        self.assertIn("read-only", rejected[2])

    def test_intake_requires_review_after_preferences_change(self):
        status, _, review = self.request("GET", "/?view=intake")
        self.assertEqual(status, 200)
        old_revision = self.revision(review)
        profile = dict(workflow.PROFILE, titles=["Synthetic Analyst"], work_model="remote")
        self.assertEqual(self.submit("save", "profile", content=json.dumps(profile))[0], 303)
        self.assertNotIn("linkedin.com/jobs", self.request("GET", "/?view=discover")[2])
        self.assertEqual(self.submit("confirm-intake", "", revision=old_revision)[0], 400)
        review = self.request("GET", "/?view=intake")[2]
        self.assertIn("Synthetic Analyst", review)
        self.assertIn("Jordan Example", review)
        self.assertEqual(self.submit("confirm-intake", "", revision=self.revision(review))[0], 303)
        self.assertIn("linkedin.com/jobs", self.request("GET", "/?view=discover")[2])

    def test_refresh_approved_boards(self):
        source = {"provider": "ashby", "board": "example", "company": "Example Labs"}
        profile = dict(workflow.PROFILE, titles=["Security Analyst"], job_sources=[source])
        self.assertEqual(self.submit("save", "profile", content=json.dumps(profile))[0], 303)
        review = self.request("GET", "/?view=intake")[2]
        self.assertEqual(self.submit("confirm-intake", "", revision=self.revision(review))[0], 303)
        feed = {"jobs": [{
            "title": "Security Analyst", "jobUrl": "https://jobs.ashbyhq.com/example/analyst",
            "descriptionPlain": "Review AWS security alerts.", "location": "Chicago",
        }]}
        with patch("discovery.read_feed", return_value=feed) as read_feed:
            self.assertEqual(self.submit("refresh-discovery", "", token="wrong")[0], 403)
            read_feed.assert_not_called()
            result = self.follow(self.submit("refresh-discovery", ""))
            read_feed.assert_called_once_with(
                "https://api.ashbyhq.com/posting-api/job-board/example?includeCompensation=true"
            )
        self.assertIn("Boards refreshed", result)
        self.assertIn("jobs.ashbyhq.com/example/analyst", result)
        self.assertIn("Security Analyst", self.request("GET", "/?view=rank")[2])
        with patch("discovery.read_feed", side_effect=OSError):
            self.assertEqual(self.submit("refresh-discovery", "")[0], 400)
        self.assertIn("jobs.ashbyhq.com/example/analyst", self.request("GET", "/?view=discover")[2])

    def test_skip_records_reason_and_blocks_preparation(self):
        rank = self.request("GET", "/?view=rank")[2]
        href = unescape(re.search(r'href="([^"]*view=case[^"]*)"', rank)[1])
        job_id = re.search(r"id=([0-9a-f]{12})", href)[1]
        revision = self.revision(self.request("GET", href)[2])
        page = self.follow(self.submit("select-job", "skip", job_id, revision=revision,
                                       reason="Role outside target scope"))
        self.assertIn("Skipped · Role outside target scope", page)
        self.assertEqual(self.submit("prepare", job_id=job_id)[0], 400)
        self.assertEqual(self.submit("select-job", "shortlist", job_id, revision=revision)[0], 400)


if __name__ == "__main__":
    unittest.main()
