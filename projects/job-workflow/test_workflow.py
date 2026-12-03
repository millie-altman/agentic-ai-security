import contextlib
from base64 import b64decode
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import vault
import workflow


@unittest.skipUnless(os.name == "nt", "Windows DPAPI required")
class EncryptedWorkflowTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.local = Path(temp.name) / "local"
        patch_local = patch.object(workflow, "LOCAL", self.local)
        patch_local.start()
        self.addCleanup(patch_local.stop)
        self.cli("init")

    def cli(self, *args, stdin="", error=None):
        out = io.StringIO()
        with (
            patch.object(sys, "argv", ["workflow.py", *args]),
            patch.object(sys, "stdin", io.StringIO(stdin)),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(out),
        ):
            if error is None:
                try:
                    workflow.main()
                except SystemExit as failure:
                    self.fail(out.getvalue() or str(failure))
            else:
                with self.assertRaises(SystemExit) as failure:
                    workflow.main()
                self.assertEqual(failure.exception.code, 1)
                self.assertIn(error, out.getvalue())
        return out.getvalue()

    def test_encrypted_workflow_and_approval_gates(self):
        marker = "synthetic-person@example.invalid"
        settings = dict(workflow.PROFILE, titles=["Security Engineer"],
                        location="Chicago", companies=["Example"],
                        exclude=["clearance"], answers={"Email": marker})
        job = dict(workflow.JOB, title="Security Engineer", company="Example",
                   url="https://example.invalid/job?utm_source=board",
                   description="Python and incident response required.",
                   required=["Python", "incident response"], questions=["Email", "City"])
        duplicate = dict(job, url="https://example.invalid/job")
        excluded = dict(job, url="https://example.invalid/other", description="clearance")
        self.cli("import", "resume", stdin=f"Python experience\n{marker}")
        self.cli("import", "profile", stdin=json.dumps(settings))
        self.cli("import", "jobs", stdin=json.dumps([job, duplicate, excluded]))
        self.cli("import", "profile", stdin="{}", error="Field 'titles'")
        self.cli("discover", error="confirm intake")
        review = self.cli("intake")
        self.assertIn(marker, review)
        revision = review.split()[-1]
        self.cli("confirm-intake", revision)
        self.cli("import", "resume", stdin="Replacement", error="read-only")
        self.assertIn("Indeed", self.cli("discover"))
        ranking = self.cli("rank")
        self.assertEqual(len(re.findall(r"^[0-9a-f]{12}  Security Engineer", ranking, re.M)), 1)
        self.assertIn("Incident response", ranking)
        job_id = ranking.split()[0]
        self.assertIn("| Incident response | Required |", self.cli("ats", job_id))
        revision = next(line.split()[2] for line in ranking.splitlines()
                        if line.strip().startswith("select ") and line.endswith("shortlist"))
        self.cli("prepare", job_id, error="Checkpoint A")
        self.cli("select", job_id, "0" * 64, "shortlist", error="changed")
        self.cli("select", job_id, revision, "shortlist")
        self.cli("prepare", job_id)
        self.assertTrue(vault.exists(self.local / job_id / "ats_report.json"))
        self.cli("draft", job_id, "application", error="run approve")
        self.cli("approve", job_id, "fit", stdin="Reviewed")
        self.cli("draft", job_id, "application", error="Checkpoint B")
        review = self.cli("tailor", job_id)
        revision = review.split("Revision: ")[1].splitlines()[0]
        version = self.cli("build-resume", job_id, revision, stdin="{}").strip()
        next_version = self.cli("build-resume", job_id, revision, stdin="{}").strip()
        self.assertTrue(next_version.endswith("_v2.txt"))
        preview = self.cli("show-resume", job_id, version)
        digest = preview.split("Review hash: ")[1].strip()
        self.assertIn("Match score", self.cli("approve-resume", job_id, version, digest))
        self.cli("draft", job_id, "application", error="Checkpoint C")
        cover_preview = self.cli("cover-letter", job_id)
        self.assertIn("Python experience", cover_preview)
        cover_revision = cover_preview.split("Résumé revision: ")[1].strip()
        letter = "Dear Hiring Team,\n\nMy résumé describes my Python experience.\n\nRegards,\nExample"
        cover_version = self.cli("save-cover", job_id, cover_revision, stdin=letter).strip()
        cover_digest = self.cli("cover-letter", job_id, cover_version).split("Review hash: ")[1].strip()
        self.cli("approve-cover", job_id, cover_version, "0" * 64, error="changed")
        self.cli("approve-cover", job_id, cover_version, cover_digest)
        next_digest = self.cli("show-resume", job_id, next_version).split("Review hash: ")[1].strip()
        self.cli("approve-resume", job_id, next_version, next_digest)
        self.cli("draft", job_id, "application", error="Checkpoint C")
        self.cli("approve-resume", job_id, version, digest)
        self.cli("draft", job_id, "application")
        packet = self.cli("show", "application", job_id)
        self.assertIn(version, packet)
        self.assertIn(cover_version, packet)
        self.assertIn(letter, packet)
        self.assertIn(f"| Email | Auto-fill candidate | {marker}", packet)
        self.assertIn("No matching confirmed answer", packet)
        revision = packet.split("Review hash: ")[1].strip()
        phrase = "Submit this application to Example for Security Engineer."
        self.cli("approve", job_id, "application", "--revision", revision, stdin="Reviewed",
                 error="exact Checkpoint D")
        self.cli("approve", job_id, "application", "--revision", revision, stdin=phrase)
        self.cli("draft", job_id, "outreach", error="Record the manually submitted")
        editor = json.loads(self.cli("application-fields", job_id))
        editor["fields"].append({"label": "Expected salary"})
        self.cli("import", "application", job_id, stdin=json.dumps(editor))
        self.cli("complete", job_id, "application", error="run approve")
        updated = self.cli("show", "application", job_id)
        self.assertIn("| Expected salary | User-only |  |", updated)
        revision = updated.split("Review hash: ")[1].strip()
        self.cli("approve", job_id, "application", "--revision", revision, stdin=phrase)
        self.cli("complete", job_id, "application", stdin="Submitted")
        self.cli("complete", job_id, "application", error="already been recorded")
        self.cli("import", "application", job_id, stdin="Edited", error="closed")
        self.cli("draft", job_id, "outreach")
        self.cli("complete", job_id, "outreach", error="run approve")
        self.cli("import", "outreach", job_id, stdin=f"Verified contact: {marker}")
        self.cli("approve", job_id, "outreach", stdin=f"Approved {marker}")
        self.cli("complete", job_id, "outreach", stdin="Sent")
        for record in self.local.rglob("*"):
            if record.is_file():
                self.assertEqual(record.suffix, ".dpapi")
                ciphertext = record.read_bytes()
                self.assertNotIn(marker.encode(), ciphertext)
                self.assertNotIn(marker.encode("utf-16-le"), ciphertext)

    def test_corrupted_and_swapped_records_fail_closed(self):
        resume = vault.encrypted_path(self.local / workflow.BASE)
        profile = vault.encrypted_path(self.local / "profile.json")
        self.cli("import", "resume", stdin="Synthetic résumé")
        ciphertext = resume.read_bytes()
        profile.write_bytes(ciphertext)
        self.cli("show", "profile", error="Windows could not process")
        resume.write_bytes(ciphertext[:-1] + bytes([ciphertext[-1] ^ 1]))
        self.cli("show", "resume", error="Windows could not process")

    def test_docx_intake_preserves_original_and_extracts_work_history(self):
        document = self.local.parent / "synthetic.docx"
        lines = ("Experience", "Analyst | Example Labs | 2020–2024", "- Reviewed alerts")
        paragraphs = "".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in lines)
        with ZipFile(document, "w") as archive:
            archive.writestr(
                "word/document.xml",
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                f"<w:body>{paragraphs}</w:body></w:document>",
            )
        self.cli("import", "resume", stdin="Date of birth: synthetic", error="Remove sensitive")
        self.cli("import", "resume", "--file", str(document))
        base = workflow.read_json(self.local / workflow.BASE)
        self.assertEqual(b64decode(base["original"]), document.read_bytes())
        settings, _ = workflow.intake_preview()
        work = settings["resume_profile"]["work_history"]
        self.assertEqual(work[0]["employer"], "Example Labs")
        self.assertEqual(work[0]["bullets"], ["Reviewed alerts"])

    def test_cli_discovery_requires_approved_sources(self):
        self.cli("import", "resume", stdin="Synthetic analyst")
        source = {"provider": "lever", "board": "example", "company": "Example Labs"}
        settings = dict(workflow.PROFILE, titles=["Security Analyst"],
                        title_synonyms=["SOC Analyst"], job_sources=[source])
        self.cli("import", "profile", stdin=json.dumps(settings))
        feed = [{
            "text": "SOC Analyst", "hostedUrl": "https://jobs.lever.co/example/1",
            "descriptionPlain": "Monitor cloud alerts.",
        }]
        with patch("discovery.read_feed", return_value=feed) as read_feed:
            self.cli("discover", "--refresh", error="confirm intake")
            read_feed.assert_not_called()
            self.cli("confirm-intake", self.cli("intake").split()[-1])
            self.assertIn("SOC Analyst", self.cli("discover", "--refresh"))
            read_feed.assert_called_once()
        self.assertIn("SOC Analyst", self.cli("rank"))
        settings["job_sources"] = []
        self.cli("import", "profile", stdin=json.dumps(settings))
        self.cli("confirm-intake", self.cli("intake").split()[-1])
        self.cli("discover", "--refresh", error="public job boards")
        self.assertNotIn("jobs.lever.co/example/1", self.cli("discover"))


if __name__ == "__main__":
    unittest.main()
