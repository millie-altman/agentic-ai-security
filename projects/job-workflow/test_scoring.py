import unittest

import scoring


class ScoringTest(unittest.TestCase):
    def test_full_match_and_deal_breaker_cap(self):
        job = {"title": "Senior Security Engineer", "description": "security controls " * 25,
               "industry": "Healthcare", "location": "Chicago", "work_model": "hybrid",
               "salary_range": "USD 100k–130k/year", "minimum_years": 4}
        settings = {"titles": ["Security Engineer"], "seniority": "Senior", "experience_years": 5,
                    "experience_industries": ["Healthcare"], "location": "Chicago, IL",
                    "work_model": "hybrid", "salary_range": "USD 120k–140k/year"}
        rows = [{"term": term, "priority": priority, "status": "Present"}
                for term, priority in (("Python", "Required"), ("AWS", "Preferred"))]
        result = scoring.score(job, settings, rows, [])
        self.assertEqual((result["total"], result["band"], result["confidence"]), (100, "Strong", "High"))
        self.assertEqual(len(result["components"]), 6)
        self.assertEqual(len(result["reasons"]), 3)
        capped = scoring.score(job, settings, rows, ["relocation required"])
        self.assertEqual((capped["total"], capped["band"]), (40, "Weak"))
        self.assertIn("relocation required", capped["gaps"][0])

    def test_custom_weights_and_uncertainty(self):
        weights = dict.fromkeys(scoring.WEIGHTS, 0)
        weights["required"] = 100
        scoring.validate_weights(weights)
        with self.assertRaises(ValueError):
            scoring.validate_weights({"required": 100})
        settings = {"titles": ["Analyst"], "location": "", "match_weights": weights}
        job = {"title": "Analyst", "description": "Open role", "location": "", "work_model": "unknown",
               "salary_range": None}
        result = scoring.score(job, settings, [], [])
        self.assertEqual((result["total"], result["confidence"]), (50, "Low"))
        self.assertFalse(result["components"][0]["known"])
