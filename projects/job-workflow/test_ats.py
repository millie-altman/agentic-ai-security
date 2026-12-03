import unittest

import ats


class ATSReportTest(unittest.TestCase):
    def test_priorities_counts_and_evidence(self):
        job = {
            "title": "JavaScript Engineer",
            "description": (
                "Requirements:\n- JS and AWS\n- JavaScript required, SQL preferred.\n"
                "Preferred qualifications:\n- Terraform and CISSP\n"
                "Responsibilities:\n- Use Terraform to review infrastructure."
            ),
            "required": ["JS", "Python"], "preferred": ["JavaScript"],
        }
        settings = {"titles": [], "skills": ["SQL"]}
        resume = "Skills: Terraform\nExperience\nBuilt JavaScript apps on Azure.\nNo experience with CISSP."
        rows = ats.report(job, settings, resume)
        terms = {row["term"]: row for row in rows}
        self.assertEqual(rows[0]["term"], "JavaScript")
        self.assertEqual(terms["JavaScript"]["frequency"], 3)
        self.assertEqual(terms["JavaScript"]["placements"]["Requirements"], 2)
        self.assertEqual(terms["JavaScript"]["status"], "Present")
        self.assertEqual(terms["Terraform"]["status"], "Present but weak")
        self.assertEqual(terms["Terraform"]["placements"]["Responsibilities"], 1)
        self.assertEqual(terms["SQL"]["priority"], "Preferred")
        self.assertEqual(terms["AWS"]["status"], "Gap (transferable)")
        self.assertEqual(terms["CISSP"]["status"], "Gap (missing)")
        self.assertEqual(terms["Python"]["frequency"], 0)

    def test_ambiguous_pm_requires_local_context(self):
        settings = {"titles": [], "skills": []}
        job = {"title": "Team Lead", "description": "PM experience required. Office closes at 5 PM.",
               "required": [], "preferred": []}
        unresolved = ats.report(job, settings, "Project Manager")
        self.assertEqual([(row["term"], row["frequency"]) for row in unresolved], [("PM", 1)])
        self.assertIn("ambiguous", unresolved[0]["explanation"])
        job["description"] = "PM experience with a product roadmap is required."
        report = ats.report(job, settings, "Project Manager")
        self.assertEqual([(row["term"], row["status"]) for row in report],
                         [("Product Manager", "Gap (missing)")])
