"""Write results to CSV and/or SQLite. SQLite keeps history across scheduled runs."""
from __future__ import annotations

import csv
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .extract import Job

COLUMNS = ["job_id", "title", "company", "location", "remote", "pay_min", "pay_max", "currency",
           "pay_period", "skills", "url", "source", "source_id", "posted_at"]


def to_csv(jobs: list[Job], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        for job in jobs:
            row = job.as_row()
            writer.writerow({c: row.get(c) for c in COLUMNS})
    return path


def to_sqlite(jobs: list[Job], path: str | Path) -> tuple[int, int]:
    """Upsert by job_id. Returns (new, updated). first_seen stays as the first run that saw the job."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    con = sqlite3.connect(path)
    cols = ", ".join(f"{c} TEXT" for c in COLUMNS if c != "job_id")
    con.execute(f"CREATE TABLE IF NOT EXISTS jobs (job_id TEXT PRIMARY KEY, {cols}, first_seen TEXT, last_seen TEXT)")
    new = updated = 0
    for job in jobs:
        row = job.as_row()
        exists = con.execute("SELECT 1 FROM jobs WHERE job_id = ?", (job.job_id,)).fetchone()
        values = [row.get(c) for c in COLUMNS]
        if exists:
            sets = ", ".join(f"{c} = ?" for c in COLUMNS[1:])
            con.execute(f"UPDATE jobs SET {sets}, last_seen = ? WHERE job_id = ?", values[1:] + [now, job.job_id])
            updated += 1
        else:
            con.execute(f"INSERT INTO jobs ({', '.join(COLUMNS)}, first_seen, last_seen) VALUES ({', '.join('?' * (len(COLUMNS) + 2))})",
                        values + [now, now])
            new += 1
    con.commit()
    con.close()
    return new, updated
