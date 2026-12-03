import unittest

import form_assist


class FormAssistanceTest(unittest.TestCase):
    def test_sensitive_and_attachment_fields_cannot_be_overridden(self):
        materials = {"resume": {"version": "resume_v1.txt"}, "cover": {"version": "cover_v1.json"}}
        inputs = [{"label": "Date of birth:"}, {"label": "Desired salary"},
                  {"label": "Upload résumé"}, {"label": "Graduation date"}]
        rows = form_assist.rows(inputs, {"desired salary": "confidential", "graduation date": "2024"},
                                "Education\nClass of 2022", "", [], materials)
        self.assertEqual([row["answer"] for row in rows], ["", "", "resume_v1.txt", "2024"])
        self.assertEqual(rows[0]["category"], "User-only")
        self.assertIn("No exact match", rows[-1]["flag"])
        with self.assertRaisesRegex(ValueError, "overrides blank"):
            form_assist.rows([{"label": "Visa sponsorship", "answer": "No"}], {}, "", "", [], materials)

    def test_destination_must_match_employer_or_ats_tenant(self):
        posting = "https://boards.greenhouse.io/example/jobs/123"
        form = "https://job-boards.greenhouse.io/example/jobs/123"
        self.assertEqual(form_assist.destination(form, posting), form)
        for url in ("https://job-boards.greenhouse.io/other/jobs/123",
                    "https://job-boards.greenhouse.io/example/%2e%2e/other/jobs/123",
                    "https://bad.invalid/example/jobs/123",
                    "https://boards.greenhouse.io/example/jobs/123?session_token=fake",
                    "https://boards.greenhouse.io/example/jobs/123#redirect"):
            with self.assertRaises(ValueError):
                form_assist.destination(url, posting)
