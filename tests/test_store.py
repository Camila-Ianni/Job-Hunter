import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from job_hunter.store import Store


PROFILE = {"education": [], "english": {}, "skills": {}, "target_roles": [], "locations": [], "preferences": {}}


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name) / "jobs.db", PROFILE)

    def tearDown(self):
        self.temp.cleanup()

    def test_empty_database_stats_and_list(self):
        self.assertEqual(self.store.stats()["total"], 0)
        self.assertEqual(self.store.list_jobs(), [])

    def test_duplicate_links_are_deduplicated_across_sources(self):
        jobs = [{"title": "Analyst", "source": "Adzuna", "url": "https://example.com/1?utm_source=x"}, {"title": "Analyst", "source": "Jooble", "url": "https://example.com/1"}]
        self.assertEqual(self.store.add_jobs(jobs), 1)
        self.assertEqual(self.store.stats()["total"], 1)

    def test_status_update_and_validation(self):
        self.store.add_jobs([{"title": "QA", "url": "https://example.com/qa"}])
        job_id = self.store.list_jobs()[0]["id"]
        self.assertTrue(self.store.update_status(job_id, "saved"))
        self.assertEqual(self.store.list_jobs(status="saved")[0]["status"], "saved")
        self.assertFalse(self.store.update_status(job_id, "surprise"))
        self.assertFalse(self.store.update_status(999, "saved"))

    def test_concurrent_writes_are_safe_and_unique(self):
        job = {"title": "QA Tester", "company": "Company", "url": "https://example.com/concurrent"}
        with ThreadPoolExecutor(max_workers=12) as pool:
            counts = list(pool.map(lambda _: self.store.add_jobs([job]), range(60)))
        self.assertEqual(sum(counts), 1)
        self.assertEqual(self.store.stats()["total"], 1)

    def test_migration_preserves_existing_row(self):
        legacy = Path(self.temp.name) / "legacy.db"
        import sqlite3
        with sqlite3.connect(legacy) as db:
            db.execute("CREATE TABLE jobs (id INTEGER PRIMARY KEY, title TEXT, company TEXT, location TEXT, url TEXT, status TEXT)")
            db.execute("INSERT INTO jobs VALUES(1,'Old vacancy','Old Co','BA','https://example.com/old','saved')")
        migrated = Store(legacy, PROFILE)
        row = migrated.list_jobs(status="saved")[0]
        self.assertEqual(row["id"], 1)
        self.assertEqual(row["title"], "Old vacancy")

    def test_database_reopen_preserves_data_and_metadata(self):
        self.store.add_jobs([{"title": "Persistent role", "url": "https://example.com/persist"}])
        self.store.set_meta("last_search", "2026-11-30T12:00:00+00:00")
        reopened = Store(Path(self.temp.name) / "jobs.db", PROFILE)
        self.assertEqual(reopened.stats()["total"], 1)
        self.assertEqual(reopened.get_meta("last_search"), "2026-11-30T12:00:00+00:00")


if __name__ == "__main__":
    unittest.main()
