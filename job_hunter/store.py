import json
import sqlite3
from pathlib import Path
from .scoring import normalize_key, score_job


class Store:
    def __init__(self, path, profile):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.profile = profile
        self.db.execute("""CREATE TABLE IF NOT EXISTS jobs (id INTEGER PRIMARY KEY, dedupe_key TEXT UNIQUE, source TEXT, external_id TEXT, title TEXT, company TEXT, location TEXT, description TEXT, url TEXT, employment_type TEXT, posted_at TEXT, score INTEGER, reasons TEXT, flags TEXT, status TEXT DEFAULT 'new', found_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
        self.db.commit()

    def add_jobs(self, jobs):
        added = 0
        for job in jobs:
            score, reasons, flags = score_job(job, self.profile)
            try:
                self.db.execute("INSERT INTO jobs(dedupe_key,source,external_id,title,company,location,description,url,employment_type,posted_at,score,reasons,flags) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", (normalize_key(job), job.get("source"), job.get("external_id"), job.get("title"), job.get("company"), job.get("location"), job.get("description"), job.get("url"), job.get("employment_type"), job.get("posted_at"), score, json.dumps(reasons), json.dumps(flags)))
                added += 1
            except sqlite3.IntegrityError:
                pass
        self.db.commit()
        return added

    def list_jobs(self, status="", minimum=0, order="score"):
        order = "found_at" if order == "recent" else "score"
        sql = f"SELECT * FROM jobs WHERE score >= ?" + (" AND status = ?" if status else "") + f" ORDER BY {order} DESC, id DESC"
        args = [minimum] + ([status] if status else [])
        result = []
        for row in self.db.execute(sql, args):
            item = dict(row)
            item["reasons"] = json.loads(item["reasons"] or "[]")
            item["flags"] = json.loads(item["flags"] or "[]")
            result.append(item)
        return result

    def update_status(self, job_id, status):
        if status not in {"new", "saved", "discarded", "applied", "review"}:
            return False
        cur = self.db.execute("UPDATE jobs SET status=? WHERE id=?", (status, job_id))
        self.db.commit()
        return cur.rowcount > 0

    def stats(self):
        return {r["status"]: r["n"] for r in self.db.execute("SELECT status, COUNT(*) n FROM jobs GROUP BY status")}
