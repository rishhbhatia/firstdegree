"""
db.py — SQLite database layer for LinkedIn Outreach Automation.
"""

import logging
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

# ── Schema ────────────────────────────────────────────────────────────────────

SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name    TEXT NOT NULL,
    last_name     TEXT NOT NULL,
    company       TEXT NOT NULL,
    linkedin_url  TEXT NOT NULL UNIQUE,
    status        TEXT NOT NULL DEFAULT 'pending',
    error_msg     TEXT,
    imported_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
    contacted_at  DATETIME
);

CREATE TABLE IF NOT EXISTS daily_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    run_date   DATE NOT NULL,
    attempted  INTEGER DEFAULT 0,
    succeeded  INTEGER DEFAULT 0,
    failed     INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
"""

VALID_STATUSES = {
    "pending",
    "contacted",
    "failed",
    "profile_not_found",
    "skipped",
    "already_connected",
    "pending_invite",
}


# ── Connection helper ─────────────────────────────────────────────────────────

def _connect(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


# ── Public API ────────────────────────────────────────────────────────────────

def init_db(db_path: str) -> None:
    """Create tables if they don't exist."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with _connect(db_path) as conn:
        conn.executescript(SCHEMA)
    logger.debug("Database initialised at %s", db_path)


def insert_contact(
    db_path: str,
    first_name: str,
    last_name: str,
    company: str,
    linkedin_url: str,
) -> str:
    """Insert a contact. Returns 'inserted' or 'skipped'."""
    try:
        with _connect(db_path) as conn:
            conn.execute(
                """
                INSERT INTO contacts (first_name, last_name, company, linkedin_url)
                VALUES (?, ?, ?, ?)
                """,
                (first_name.strip(), last_name.strip(), company.strip(), linkedin_url.strip()),
            )
        return "inserted"
    except sqlite3.IntegrityError:
        return "skipped"


def get_pending_contacts(db_path: str, limit: int) -> list[dict]:
    """Return up to `limit` pending contacts ordered by id."""
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM contacts WHERE status = 'pending' ORDER BY id LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def update_contact_status(
    db_path: str,
    contact_id: int,
    status: str,
    error_msg: str | None = None,
) -> None:
    """Update a contact's status. Sets contacted_at when status is 'contacted'."""
    if status not in VALID_STATUSES:
        raise ValueError(f"Invalid status: {status!r}. Must be one of {VALID_STATUSES}")
    contacted_at = datetime.utcnow().isoformat() if status == "contacted" else None
    with _connect(db_path) as conn:
        conn.execute(
            """
            UPDATE contacts
            SET status = ?,
                error_msg = ?,
                contacted_at = COALESCE(?, contacted_at)
            WHERE id = ?
            """,
            (status, error_msg, contacted_at, contact_id),
        )
    logger.debug("Contact %d → %s", contact_id, status)


def log_run(
    db_path: str,
    run_date: str,
    attempted: int,
    succeeded: int,
    failed: int,
) -> None:
    """Insert a daily_log entry."""
    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO daily_log (run_date, attempted, succeeded, failed)
            VALUES (?, ?, ?, ?)
            """,
            (run_date, attempted, succeeded, failed),
        )
    logger.debug("Logged run: date=%s attempted=%d succeeded=%d failed=%d",
                 run_date, attempted, succeeded, failed)


def get_daily_contacted_count(db_path: str, run_date: str) -> int:
    """Count contacts successfully contacted on a specific date (YYYY-MM-DD)."""
    with _connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS n FROM contacts
            WHERE status = 'contacted'
              AND DATE(contacted_at) = ?
            """,
            (run_date,),
        ).fetchone()
    return row["n"] if row else 0


def get_weekly_contacted_count(db_path: str) -> int:
    """Count contacts successfully contacted in the last 7 days."""
    cutoff = (datetime.utcnow() - timedelta(days=7)).isoformat()
    with _connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS n FROM contacts
            WHERE status = 'contacted'
              AND contacted_at >= ?
            """,
            (cutoff,),
        ).fetchone()
    return row["n"] if row else 0


def get_status_counts(db_path: str) -> dict[str, int]:
    """Return a dict of {status: count} for all contacts."""
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS n FROM contacts GROUP BY status"
        ).fetchall()
    counts = {s: 0 for s in VALID_STATUSES}
    for r in rows:
        counts[r["status"]] = r["n"]
    counts["total"] = sum(counts.values())
    return counts


def list_contacts_by_status(db_path: str, status: str, limit: int = 50) -> list[dict]:
    """Return contacts filtered by status."""
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM contacts WHERE status = ? ORDER BY id LIMIT ?",
            (status, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def get_daily_logs(db_path: str, limit: int = 30) -> list[dict]:
    """Return recent daily_log entries, newest first."""
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM daily_log ORDER BY run_date DESC, id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def reset_contact(db_path: str, contact_id: int) -> bool:
    """Reset a single contact back to pending. Returns True if found."""
    with _connect(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE contacts
            SET status = 'pending', error_msg = NULL, contacted_at = NULL
            WHERE id = ?
            """,
            (contact_id,),
        )
    return cur.rowcount > 0


def reset_failed_contacts(db_path: str) -> int:
    """Reset all failed contacts back to pending. Returns count reset."""
    with _connect(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE contacts
            SET status = 'pending', error_msg = NULL, contacted_at = NULL
            WHERE status = 'failed'
            """
        )
    return cur.rowcount
