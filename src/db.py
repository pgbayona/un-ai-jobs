"""SQLite database layer for UN AI jobs."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "jobs.db"

DDL = """
CREATE TABLE IF NOT EXISTS jobs (
    vacancy_id   TEXT PRIMARY KEY,
    url          TEXT NOT NULL,
    title        TEXT,
    organization TEXT,
    grade        TEXT,
    duty_station TEXT,
    deadline     TEXT,
    description  TEXT,
    skills       TEXT,   -- JSON array
    education    TEXT,   -- JSON array
    themes       TEXT,   -- JSON array of search themes that matched
    first_seen   TEXT NOT NULL,
    last_seen    TEXT NOT NULL
);
"""


def get_conn(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(DDL)
    return conn


def upsert_job(conn: sqlite3.Connection, job: dict) -> str:
    """Insert new job or update last_seen + any newly found fields. Returns 'new' or 'updated'."""
    now = datetime.now(timezone.utc).isoformat()
    existing = conn.execute(
        "SELECT vacancy_id, themes FROM jobs WHERE vacancy_id = ?", (job["vacancy_id"],)
    ).fetchone()

    if existing is None:
        conn.execute(
            """INSERT INTO jobs
               (vacancy_id, url, title, organization, grade, duty_station,
                deadline, description, skills, education, themes, first_seen, last_seen)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                job["vacancy_id"],
                job.get("url", ""),
                job.get("title"),
                job.get("organization"),
                job.get("grade"),
                job.get("duty_station"),
                job.get("deadline"),
                job.get("description"),
                json.dumps(job.get("skills", [])),
                json.dumps(job.get("education", [])),
                json.dumps(job.get("themes", [])),
                now,
                now,
            ),
        )
        return "new"

    # Merge themes so we accumulate all themes that ever matched this job
    old_themes = set(json.loads(existing["themes"] or "[]"))
    new_themes = old_themes | set(job.get("themes", []))
    conn.execute(
        "UPDATE jobs SET last_seen=?, themes=? WHERE vacancy_id=?",
        (now, json.dumps(sorted(new_themes)), job["vacancy_id"]),
    )
    return "updated"


def known_ids(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT vacancy_id FROM jobs").fetchall()
    return {r["vacancy_id"] for r in rows}
