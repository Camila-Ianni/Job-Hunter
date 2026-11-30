"""Small SQLite repository. Connections are scoped per operation for thread safety."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .scoring import normalize_key, score_job

STATUSES = {"new", "saved", "discarded", "applied", "review"}


class Store:
    def __init__(self, path, profile):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.profile = profile
        self.initialize()

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15, isolation_level="DEFERRED")
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=15000")
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def initialize(self):
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
              id INTEGER PRIMARY KEY, dedupe_key TEXT, source TEXT, external_id TEXT,
              title TEXT, company TEXT, location TEXT, description TEXT, url TEXT,
              employment_type TEXT, posted_at TEXT, score INTEGER NOT NULL DEFAULT 0,
              reasons TEXT NOT NULL DEFAULT '[]', flags TEXT NOT NULL DEFAULT '[]',
              status TEXT NOT NULL DEFAULT 'new', found_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            # Add newer columns in place; existing rows and identifiers are preserved.
            columns = {r["name"] for r in db.execute("PRAGMA table_info(jobs)")}
            additions = {
                "dedupe_key": "TEXT", "source": "TEXT", "external_id": "TEXT", "title": "TEXT",
                "company": "TEXT", "location": "TEXT", "description": "TEXT", "url": "TEXT",
                "employment_type": "TEXT", "posted_at": "TEXT", "score": "INTEGER NOT NULL DEFAULT 0",
                "reasons": "TEXT NOT NULL DEFAULT '[]'", "flags": "TEXT NOT NULL DEFAULT '[]'",
                "status": "TEXT NOT NULL DEFAULT 'new'", "found_at": "TEXT",
            }
            for name, declaration in additions.items():
                if name not in columns:
                    db.execute(f"ALTER TABLE jobs ADD COLUMN {name} {declaration}")
            db.execute("UPDATE jobs SET found_at=CURRENT_TIMESTAMP WHERE found_at IS NULL")
            db.execute("CREATE TABLE IF NOT EXISTS app_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS jobs_score_found_idx ON jobs(score DESC, found_at DESC)")
            db.execute("CREATE INDEX IF NOT EXISTS jobs_status_idx ON jobs(status)")
            # Repair historical duplicate keys before enforcing uniqueness.
            seen = set()
            for row in db.execute("SELECT id, dedupe_key, title, company, location, url FROM jobs ORDER BY id"):
                key = normalize_key(dict(row))
                if not key:
                    key = f"legacy-id:{row['id']}"
                if key in seen:
                    key = f"{key}#legacy:{row['id']}"
                seen.add(key)
                db.execute("UPDATE jobs SET dedupe_key=? WHERE id=?", (key, row["id"]))
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS jobs_dedupe_key_idx ON jobs(dedupe_key)")

    def add_jobs(self, jobs):
        added = 0
        with self.connect() as db:
            for job in jobs:
                key = normalize_key(job)
                if not key or not str(job.get("title") or "").strip():
                    continue
                score, reasons, flags = score_job(job, self.profile)
                cur = db.execute("""INSERT OR IGNORE INTO jobs
                    (dedupe_key,source,external_id,title,company,location,description,url,employment_type,posted_at,score,reasons,flags)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (key, job.get("source"), job.get("external_id"), job.get("title"), job.get("company"),
                     job.get("location"), job.get("description"), job.get("url"), job.get("employment_type"),
                     job.get("posted_at"), score, json.dumps(reasons, ensure_ascii=False), json.dumps(flags, ensure_ascii=False)))
                added += cur.rowcount
        return added

    def list_jobs(self, status="", minimum=0, order="score"):
        sort = "found_at DESC, id DESC" if order == "recent" else "score DESC, found_at DESC, id DESC"
        sql = "SELECT * FROM jobs WHERE score >= ?"
        args = [minimum]
        if status:
            sql += " AND status = ?"
            args.append(status)
        result = []
        with self.connect() as db:
            for row in db.execute(sql + " ORDER BY " + sort, args):
                item = dict(row)
                for key in ("reasons", "flags"):
                    try:
                        item[key] = json.loads(item[key] or "[]")
                    except (TypeError, json.JSONDecodeError):
                        item[key] = []
                result.append(item)
        return result

    def update_status(self, job_id, status):
        if status not in STATUSES or not isinstance(job_id, int) or job_id < 1:
            return False
        with self.connect() as db:
            cur = db.execute("UPDATE jobs SET status=? WHERE id=?", (status, job_id))
            return cur.rowcount > 0

    def stats(self):
        with self.connect() as db:
            counts = {r["status"]: r["n"] for r in db.execute("SELECT status, COUNT(*) n FROM jobs GROUP BY status")}
            return {status: counts.get(status, 0) for status in sorted(STATUSES)} | {"total": sum(counts.values())}

    def set_meta(self, key, value):
        with self.connect() as db:
            db.execute("INSERT INTO app_meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))

    def get_meta(self, key):
        with self.connect() as db:
            row = db.execute("SELECT value FROM app_meta WHERE key=?", (key,)).fetchone()
            return row["value"] if row else None
