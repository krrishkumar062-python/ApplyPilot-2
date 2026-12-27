"""SQLite persistence; no credentials or remote portal interactions."""
import csv
import io
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from agent import DEFAULT_PROFILE, DEMO_PROFILE, STATUSES, validate_profile, validate_job, match, draft, select_evidence

ROOT = Path(__file__).resolve().parent

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.conn() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY CHECK (id=1), data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS jobs (
               id INTEGER PRIMARY KEY, title TEXT NOT NULL, company TEXT NOT NULL, source TEXT NOT NULL,
               location TEXT NOT NULL, type TEXT NOT NULL, url TEXT NOT NULL, description TEXT NOT NULL,
               dedupe TEXT UNIQUE NOT NULL, status TEXT NOT NULL DEFAULT 'Saved', draft TEXT NOT NULL DEFAULT '',
               notes TEXT NOT NULL DEFAULT '', created TEXT NOT NULL, updated TEXT NOT NULL, applied TEXT);
            CREATE TABLE IF NOT EXISTS events (
               id INTEGER PRIMARY KEY, job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
               event TEXT NOT NULL, at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS event_lookup ON events(job_id,event);
            """)
            db.execute("INSERT OR IGNORE INTO profile VALUES(1, ?)", (json.dumps(DEFAULT_PROFILE),))

    @contextmanager
    def conn(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def profile(self):
        with self.conn() as db:
            return {**DEFAULT_PROFILE, **json.loads(db.execute("SELECT data FROM profile WHERE id=1").fetchone()[0])}

    def save_profile(self, value):
        value = validate_profile(value)
        with self.conn() as db:
            db.execute("UPDATE profile SET data=? WHERE id=1", (json.dumps(value),))
        return value

    def add(self, value):
        j = validate_job(value)
        key = j["url"] or "|".join(j[k].casefold() for k in ("source", "title", "company", "location", "type"))
        with self.conn() as db:
            fields = ("title", "company", "source", "location", "type", "url", "description")
            cur = db.execute("INSERT OR IGNORE INTO jobs(title,company,source,location,type,url,description,dedupe,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?)",
                             [j[k] for k in fields] + [key, now(), now()])
            if not cur.rowcount:
                return None
            self.event(db, cur.lastrowid, "Saved")
            return cur.lastrowid

    @staticmethod
    def event(db, job_id, message):
        db.execute("INSERT INTO events(job_id,event,at) VALUES(?,?,?)", (job_id, message, now()))

    def jobs(self):
        p = self.profile()
        with self.conn() as db:
            out = []
            for row in db.execute("""SELECT jobs.*,
                EXISTS(SELECT 1 FROM events e WHERE e.job_id=jobs.id AND e.event='Status: Interview') AS interviewed
                FROM jobs ORDER BY id DESC"""):
                j = dict(row)
                j["match"] = match(p, j)
                out.append(j)
        return sorted(out, key=lambda j: (-j["match"]["score"], -j["id"]))

    def get(self, job_id):
        p = self.profile()
        with self.conn() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                raise ValueError("Job not found.")
            j = dict(row)
            j["match"] = match(p, j)
            j["basis"] = select_evidence(p, j)
            j["events"] = [dict(r) for r in db.execute("SELECT event,at FROM events WHERE job_id=? ORDER BY id DESC", (job_id,))]
            return j

    def prepare(self, jid, style="standard"):
        j, p = self.get(jid), self.profile()
        if not any(p[k].strip() for k in ("skills", "resume", "experience", "projects")):
            raise ValueError("Add your verified skills, projects or résumé to your profile first.")
        if j["status"] not in ("Saved", "Prepared"):
            raise ValueError("Draft preparation is only available for Saved or Prepared jobs.")
        generated = draft(p, j, j["match"],style)
        with self.conn() as db:
            cur = db.execute("UPDATE jobs SET draft=?,status='Prepared',updated=? WHERE id=? AND status IN ('Saved','Prepared')", (generated, now(), jid))
            if not cur.rowcount:
                raise ValueError("Job status changed. Refresh and retry.")
            self.event(db, jid, "Draft prepared")
        return self.get(jid)

    def set_status(self, jid, status, confirmed=False):
        if status not in STATUSES:
            raise ValueError("Invalid status.")
        job = self.get(jid)
        if status == "Prepared" and not job["draft"].strip():
            raise ValueError("Prepare or save a draft first.")
        if status in ("Applied", "Interview", "Offer", "Rejected") and confirmed is not True:
            raise ValueError("Confirm the actual external application outcome first.")
        with self.conn() as db:
            db.execute("UPDATE jobs SET status=?, updated=?, applied=CASE WHEN ? IN ('Applied','Interview','Offer','Rejected') THEN COALESCE(applied,?) ELSE applied END WHERE id=?",
                       (status, now(), status, now(), jid))
            self.event(db, jid, "Status: " + status)
        return self.get(jid)

    def edit(self, jid, value):
        self.get(jid)
        text = str(value.get("draft", ""))
        notes = str(value.get("notes", ""))
        if len(text) > 20000 or len(notes) > 10000:
            raise ValueError("Draft or notes are too long.")
        with self.conn() as db:
            db.execute("UPDATE jobs SET draft=?,notes=?,updated=? WHERE id=?", (text, notes, now(), jid))
            self.event(db, jid, "Draft/notes edited")
        return self.get(jid)

    def run(self):
        p = self.profile()
        if not any(p[k].strip() for k in ("skills", "resume", "experience", "projects")):
            raise ValueError("Complete your profile before running the agent.")
        reviewed, prepared = 0, 0
        for j in self.jobs():
            if j["status"] != "Saved" or j["draft"].strip():
                continue
            reviewed += 1
            if j["match"]["score"] >= p["threshold"]:
                self.prepare(j["id"])
                prepared += 1
        return {"reviewed": reviewed, "prepared": prepared, "threshold": p["threshold"]}

    def import_csv(self, raw):
        reader = csv.DictReader(io.StringIO(raw.lstrip("\ufeff")))
        required = {"title","company","source","location","type","url","description"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError("CSV needs these column names: " + ", ".join(sorted(required)))
        added = skipped = 0
        errors = []
        for i, row in enumerate(reader, 2):
            if i > 501:
                errors.append("Stopped at 500 rows per import.")
                break
            try:
                if self.add(row) is None:
                    skipped += 1
                else:
                    added += 1
            except (ValueError, TypeError) as ex:
                if len(errors) < 20:
                    errors.append(f"Row {i}: {ex}")
        return {"added": added, "duplicates": skipped, "errors": errors}

    def demo(self):
        result = self.import_csv((ROOT / "examples/demo_jobs.csv").read_text(encoding="utf-8"))
        # Only install fictional profile with an explicit action and empty user evidence.
        p = self.profile()
        if p == DEFAULT_PROFILE:
            self.save_profile(DEMO_PROFILE)
        return result

    def clear_demo(self):
        with self.conn() as db:
            count = db.execute("DELETE FROM jobs WHERE source='Demo'").rowcount
        if self.profile() == DEMO_PROFILE:
            self.save_profile(DEFAULT_PROFILE)
        return {"removed": count}

    def export(self):
        def safe(v):
            s = str(v or "")
            return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["title","company","source","location","type","match_score","status","url","applied_at","notes"])
        for j in self.jobs():
            writer.writerow([safe(v) for v in (j["title"], j["company"], j["source"], j["location"], j["type"], j["match"]["score"], j["status"], j["url"], j["applied"], j["notes"])])
        return buf.getvalue()
