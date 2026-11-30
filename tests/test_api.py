import io
import json
import tempfile
import threading
import unittest
from pathlib import Path

from job_hunter.store import Store
from main import make_server


PROFILE = {"education": [], "english": {}, "skills": {}, "target_roles": [], "locations": [], "preferences": {}}


class _File(io.BytesIO):
    def close(self):
        # Preserve the response bytes for the in-process HTTP handler assertion.
        pass


class _Socket:
    def __init__(self, request):
        self.reader = _File(request)
        self.writer = _File()

    def makefile(self, mode, buffering=-1):
        return self.reader if "r" in mode else self.writer

    def sendall(self, data):
        self.writer.write(data)


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        store = Store(Path(self.temp.name) / "api.db", PROFILE)
        self.server = make_server("127.0.0.1", 0, store, PROFILE, lambda profile: ([], {"Adzuna": {"status": "missing_credentials", "message": "missing", "found": 0}}), bind=False)
        self.addCleanup(self.temp.cleanup)

    def call(self, method, path, payload=None, raw_body=None):
        body = raw_body if raw_body is not None else json.dumps(payload).encode() if payload is not None else b""
        request = f"{method} {path} HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\nContent-Length: {len(body)}\r\n\r\n".encode() + body
        fake = _Socket(request)
        self.server.RequestHandlerClass(fake, ("127.0.0.1", 12345), self.server)
        response = fake.writer.getvalue()
        headers, content = response.split(b"\r\n\r\n", 1)
        status = int(headers.split(b"\r\n", 1)[0].split()[1])
        return status, json.loads(content) if b"application/json" in headers else content.decode(errors="replace")

    def test_dashboard_html_served_by_request_handler(self):
        status, html = self.call("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("Job Hunter", html)
        self.assertIn("/api/status", html)

    def test_stats_jobs_empty_and_status_routes(self):
        status, stats = self.call("GET", "/api/stats")
        self.assertEqual(status, 200)
        self.assertEqual(stats["data"]["total"], 0)
        status, jobs = self.call("GET", "/api/jobs?min=0&order=score")
        self.assertEqual(status, 200)
        self.assertEqual(jobs["data"], [])
        status, source = self.call("GET", "/api/status")
        self.assertEqual(status, 200)
        self.assertIn("Adzuna", source["data"]["sources"])

    def test_manual_create_duplicate_and_status_update(self):
        status, result = self.call("POST", "/api/jobs", {"title": "QA Tester", "url": "https://example.com/1"})
        self.assertEqual(status, 201)
        self.assertEqual(result["data"]["added"], 1)
        status, duplicate = self.call("POST", "/api/jobs", {"title": "QA Tester", "url": "https://example.com/1?utm_source=x"})
        self.assertEqual(status, 200)
        self.assertTrue(duplicate["data"]["duplicate"])
        _, listing = self.call("GET", "/api/jobs")
        item_id = listing["data"][0]["id"]
        status, changed = self.call("POST", f"/api/jobs/{item_id}", {"status": "saved"})
        self.assertEqual(status, 200)
        self.assertEqual(changed["data"]["status"], "saved")

    def test_invalid_json_input_and_urls(self):
        self.assertEqual(self.call("POST", "/api/jobs", raw_body=b"{")[0], 400)
        self.assertEqual(self.call("POST", "/api/jobs", {"title": ""})[0], 400)
        self.assertEqual(self.call("POST", "/api/jobs", {"title": "x", "url": "javascript:alert(1)"})[0], 400)
        self.assertEqual(self.call("GET", "/api/jobs?min=wat")[0], 400)
        self.assertEqual(self.call("GET", "/api/jobs?status=bogus")[0], 400)
        self.assertEqual(self.call("POST", "/api/jobs/1", {"status": "bad"})[0], 400)

    def test_unknown_routes_and_missing_job(self):
        status, payload = self.call("GET", "/api/nope")
        self.assertEqual(status, 404)
        self.assertFalse(payload["ok"])
        self.assertEqual(self.call("POST", "/api/jobs/999", {"status": "saved"})[0], 404)

    def test_search_endpoint_uses_injected_fixture_searcher(self):
        status, payload = self.call("POST", "/api/search", {})
        self.assertEqual(status, 200)
        self.assertIn("sources", payload["data"])
        status, payload = self.call("POST", "/api/search", raw_body=b"{")
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["code"], "invalid_json")

    def test_concurrent_http_handler_writes_are_unique(self):
        from concurrent.futures import ThreadPoolExecutor
        def add(_):
            return self.call("POST", "/api/jobs", {"title": "Concurrent QA", "url": "https://example.com/concurrent"})[0]
        with ThreadPoolExecutor(max_workers=10) as pool:
            codes = list(pool.map(add, range(30)))
        self.assertEqual(codes.count(201), 1)
        _, listing = self.call("GET", "/api/jobs")
        self.assertEqual(len(listing["data"]), 1)


if __name__ == "__main__":
    unittest.main()
