import unittest

import tailoring


class TailoringTest(unittest.TestCase):
    def test_review_accept_edit_and_reject_preserve_base(self):
        base = ("Summary\nBuilt web tools in JS.\nSkills\nLinux, JS\nExperience\n"
                "- Supported team meetings.\n- Automated JavaScript checks.\n"
                "- Built JavaScript dashboards.")
        rows = [{"term": "JavaScript", "status": "Present", "priority": "Required"},
                {"term": "Kubernetes", "status": "Gap (missing)", "priority": "Preferred"}]
        items = tailoring.suggestions(base, rows)
        by_kind = {item["kind"]: item for item in items}
        self.assertEqual(set(by_kind), {"Summary wording", "Skills order", "Bullet order",
                                       "Quantification prompt"})
        choices = {item["id"]: {"choice": "reject"} for item in items}
        choices[by_kind["Summary wording"]["id"]] = {"choice": "accept"}
        choices[by_kind["Skills order"]["id"]] = {"choice": "edit", "text": "JS, Linux"}
        result = tailoring.assemble(base, items, choices)
        self.assertIn("Built web tools in JavaScript.", result)
        self.assertIn("JS, Linux", result)
        self.assertIn("- Supported team meetings.\n- Automated JavaScript checks.", result)
        self.assertNotIn("Kubernetes", result)
        self.assertIn("Built web tools in JS.", base)
        choices[by_kind["Quantification prompt"]["id"]] = {"choice": "accept"}
        with self.assertRaisesRegex(ValueError, "verified edit"):
            tailoring.assemble(base, items, choices)

    def test_formatting_reports_mixed_dates_and_markers(self):
        checks = tailoring.formatting("Experience\n2020 – 2022\nJan 2024\n| item | value |")
        self.assertIn("experience", checks[0])
        self.assertIn("mixed date formats", checks[1])
        self.assertIn("table", checks[2])
