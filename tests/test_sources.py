import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from job_hunter.sources import ConnectorError, extract_requirements, request_json, search_adzuna, search_all, search_jooble

ROOT = Path(__file__).parent
PROFILE = {"target_roles": ["Functional Analyst Junior", "QA Tester Junior", "Backend Developer Junior", "Application Support Junior"], "locations": ["Argentina"]}


class ConnectorTests(unittest.TestCase):
    def setUp(self):
        self.adzuna = json.loads((ROOT / "fixtures/adzuna_response.json").read_text())
        self.jooble = json.loads((ROOT / "fixtures/jooble_response.json").read_text())

    def test_adzuna_fixture_normalizes_and_rejects_bad_url(self):
        with patch.dict(os.environ, {"ADZUNA_APP_ID": "fixture-id", "ADZUNA_APP_KEY": "fixture-key", "ADZUNA_COUNTRY": "br"}):
            jobs = search_adzuna("analyst", "Argentina", transport=lambda *a, **k: self.adzuna)
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["source"], "Adzuna")
        self.assertEqual(jobs[0]["company"], "Empresa Demo")

    def test_jooble_fixture_normalizes(self):
        with patch.dict(os.environ, {"JOOBLE_API_KEY": "fixture-key"}):
            jobs = search_jooble("qa", "Argentina", transport=lambda *a, **k: self.jooble)
        self.assertEqual(jobs[0]["title"], "QA Tester Junior")
        self.assertEqual(jobs[0]["source"], "Jooble")

    def test_requirements_split_mandatory_and_preferred(self):
        required, preferred = extract_requirements("Required: SQL and at least 3 years of experience.\nLaravel experience preferred.")
        self.assertEqual(len(required), 1)
        self.assertEqual(len(preferred), 1)

    def test_missing_credentials_are_clear_and_other_source_runs(self):
        with patch.dict(os.environ, {}, clear=True):
            jobs, state = search_all(PROFILE)
        self.assertEqual(state["Jooble"]["status"], "missing_credentials")
        self.assertEqual(state["Adzuna"]["status"], "missing_credentials")
        self.assertEqual(jobs, [])

    def test_adzuna_does_not_query_unsupported_argentina_market(self):
        with patch.dict(os.environ, {"ADZUNA_APP_ID": "fixture-id", "ADZUNA_APP_KEY": "fixture-key", "ADZUNA_COUNTRY": "ar"}):
            with self.assertRaisesRegex(ConnectorError, "no ofrece el mercado 'AR'"):
                search_adzuna("analyst", "Argentina", transport=lambda *a, **k: self.adzuna)

    def test_malformed_response_fails_cleanly(self):
        with patch.dict(os.environ, {"JOOBLE_API_KEY": "fixture-key"}):
            with self.assertRaises(ConnectorError):
                search_jooble("qa", "Argentina", transport=lambda *a, **k: {"jobs": "not-an-array"})

    def test_common_http_statuses_are_translated_without_url_or_secret(self):
        import urllib.error
        for status in (400, 401, 403, 404, 429, 500):
            with self.subTest(status=status):
                error = urllib.error.HTTPError("https://jooble.org/api/private-key", status, "message", {}, None)
                with patch("urllib.request.urlopen", side_effect=error):
                    with self.assertRaisesRegex(ConnectorError, f"HTTP {status}") as caught:
                        request_json("https://example.test/api")
                self.assertNotIn("private-key", str(caught.exception))

    def test_one_connector_failure_does_not_block_other(self):
        def broken(*args):
            raise ConnectorError("fixture outage")
        with patch.dict(os.environ, {"ADZUNA_APP_ID": "fixture-id", "ADZUNA_APP_KEY": "fixture-key", "JOOBLE_API_KEY": "fixture-key"}):
            jobs, states = search_all(PROFILE, {"Adzuna": broken, "Jooble": lambda *a: [{"title": "QA", "url": "https://example.com/qa"}]})
        self.assertEqual(states["Adzuna"]["status"], "error")
        self.assertEqual(states["Jooble"]["status"], "ok")
        self.assertTrue(jobs)


if __name__ == "__main__":
    unittest.main()
