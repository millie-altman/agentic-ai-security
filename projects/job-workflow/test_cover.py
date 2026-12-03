import unittest

import cover


class CoverLetterTest(unittest.TestCase):
    def test_draft_uses_supported_evidence_and_cites_posting(self):
        job = {"title": "Security Engineer", "company": "Example", "url": "https://example.invalid/job",
               "description": "Responsibilities:\nMaintain cloud infrastructure for the platform team."}
        rows = [{"term": "AWS", "priority": "Required", "status": "Present",
                 "evidence": "- Maintained AWS deployment scripts"},
                {"term": "Azure", "priority": "Required", "status": "Gap (transferable)",
                 "evidence": "Worked with GCP"}]
        text, source = cover.draft(job, rows, "warm")
        self.assertTrue(text.startswith("Hello Hiring Team"))
        self.assertIn("Maintained AWS deployment scripts", text)
        self.assertNotIn("GCP", text)
        self.assertEqual(source["url"], job["url"])
        self.assertTrue(source["verified"])
        mapped = [row for paragraph in cover.paragraph_map(text, rows) for row in paragraph["requirements"]]
        self.assertEqual([row["term"] for row in mapped], ["AWS"])

    def test_unverified_company_claim_is_omitted(self):
        job = {"title": "Engineer", "company": "Example", "url": "https://example.invalid/job",
               "description": "Open role.", "company_info": {"fact": "Unverified launch",
               "url": "https://example.invalid/story", "verified": False}}
        text, source = cover.draft(job, [], "direct")
        self.assertNotIn(source["fact"], text)
        self.assertFalse(source["verified"])
