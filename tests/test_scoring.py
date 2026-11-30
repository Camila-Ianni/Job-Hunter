import unittest

from job_hunter.scoring import normalize_key, score_job


PROFILE = {
    "education": [{"degree": "Analista de Sistemas"}],
    "english": {"level": "B2"},
    "skills": {"programming": ["PHP", "Laravel", "SQL"]},
    "target_roles": ["Functional Analyst Junior", "QA Tester Junior"],
    "locations": ["Argentina", "Buenos Aires"],
    "preferences": {"part_time": True},
}


class ScoringTests(unittest.TestCase):
    def test_explicit_matches_are_explained(self):
        score, reasons, flags = score_job({"title": "Functional Analyst Junior", "description": "Laravel and SQL required", "location": "Buenos Aires", "company": "X"}, PROFILE)
        self.assertGreaterEqual(score, 50)
        self.assertTrue(any("Laravel" in x or "laravel" in x.lower() for x in reasons))
        self.assertEqual(flags, [])

    def test_generic_keyword_does_not_create_role_match(self):
        score, reasons, _ = score_job({"title": "IT Generalist", "description": "Good opportunities and software", "location": "Unknown"}, PROFILE)
        self.assertIn("Rol: sin coincidencia clara (0/15)", reasons)
        self.assertLess(score, 40)

    def test_mandatory_seniority_is_a_hard_flag(self):
        score, _, flags = score_job({"title": "Backend Developer", "description": "Required: at least 5 years of experience"}, PROFILE)
        self.assertLessEqual(score, 49)
        self.assertTrue(any("5 años" in x for x in flags))

    def test_preferred_experience_is_not_a_hard_filter(self):
        score, _, flags = score_job({"title": "Backend Developer Junior", "description": "5 years of experience preferred", "company": "Company"}, PROFILE)
        self.assertGreater(score, 0)
        self.assertEqual(flags, [])

    def test_unspecified_english_is_neutral(self):
        _, reasons, _ = score_job({"title": "QA Tester Junior"}, PROFILE)
        self.assertTrue(any("neutral" in x for x in reasons))

    def test_dedupe_removes_tracking_parameters(self):
        a = normalize_key({"url": "https://www.example.com/job/1?utm_source=x&ref=ad"})
        b = normalize_key({"url": "https://example.com/job/1"})
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
