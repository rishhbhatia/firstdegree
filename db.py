"""
db.py — SQLite database layer for LinkedIn Outreach Automation.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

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

CREATE TABLE IF NOT EXISTS connections (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    linkedin_url        TEXT NOT NULL UNIQUE,
    first_name          TEXT DEFAULT '',
    last_name           TEXT DEFAULT '',
    full_name           TEXT DEFAULT '',
    headline            TEXT DEFAULT '',
    company             TEXT DEFAULT '',
    location            TEXT DEFAULT '',
    about               TEXT DEFAULT '',
    connected_date      TEXT DEFAULT '',
    current_title       TEXT DEFAULT '',
    experience_summary  TEXT DEFAULT '',
    education_summary   TEXT DEFAULT '',
    skills              TEXT DEFAULT '',
    profile_scraped     INTEGER DEFAULT 0,
    scraped_at          DATETIME DEFAULT CURRENT_TIMESTAMP,
    profile_scraped_at  DATETIME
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
    conn = sqlite3.connect(db_path, timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _db_locked_exit() -> None:
    import sys
    print("Database is locked — another instance may be running. Wait a moment and try again.")
    sys.exit(1)


# ── Public API ────────────────────────────────────────────────────────────────

def init_db(db_path: str) -> None:
    """Create tables if they don't exist."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    try:
        with _connect(db_path) as conn:
            conn.executescript(SCHEMA)
    except sqlite3.OperationalError as e:
        if "database is locked" in str(e).lower():
            _db_locked_exit()
        raise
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
    try:
        with _connect(db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM contacts WHERE status = 'pending' ORDER BY id LIMIT ?",
                (limit,),
            ).fetchall()
    except sqlite3.OperationalError as e:
        if "database is locked" in str(e).lower():
            _db_locked_exit()
        raise
    return [dict(r) for r in rows]


def update_contact_status(
    db_path: str,
    contact_id: int,
    status: str,
    error_msg: Optional[str] = None,
) -> None:
    """Update a contact's status. Sets contacted_at when status is 'contacted'."""
    if status not in VALID_STATUSES:
        raise ValueError(f"Invalid status: {status!r}. Must be one of {VALID_STATUSES}")
    contacted_at = datetime.utcnow().isoformat() if status == "contacted" else None
    try:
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
    except sqlite3.OperationalError as e:
        if "database is locked" in str(e).lower():
            _db_locked_exit()
        raise
    logger.debug("Contact %d → %s", contact_id, status)


def log_run(
    db_path: str,
    run_date: str,
    attempted: int,
    succeeded: int,
    failed: int,
) -> None:
    """Insert a daily_log entry."""
    try:
        with _connect(db_path) as conn:
            conn.execute(
                """
                INSERT INTO daily_log (run_date, attempted, succeeded, failed)
                VALUES (?, ?, ?, ?)
                """,
                (run_date, attempted, succeeded, failed),
            )
    except sqlite3.OperationalError as e:
        if "database is locked" in str(e).lower():
            _db_locked_exit()
        raise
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


# ── Connections CRUD ──────────────────────────────────────────────────────────

def upsert_connection(db_path: str, conn_data) -> str:
    """
    Insert or update a connection record.
    conn_data can be a ConnectionData dataclass or a dict.
    Returns 'inserted', 'updated', or 'skipped' (no changes detected).
    """
    from dataclasses import asdict
    import dataclasses

    if dataclasses.is_dataclass(conn_data):
        data = asdict(conn_data)
    else:
        data = dict(conn_data)

    url = data.get("linkedin_url", "").strip()
    if not url:
        return "skipped"

    with _connect(db_path) as conn:
        existing = conn.execute(
            "SELECT id FROM connections WHERE linkedin_url = ?", (url,)
        ).fetchone()

        if existing is None:
            conn.execute(
                """
                INSERT INTO connections
                    (linkedin_url, first_name, last_name, full_name, headline,
                     company, location, about, connected_date,
                     current_title, experience_summary, education_summary, skills,
                     scraped_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """,
                (
                    url,
                    data.get("first_name", ""),
                    data.get("last_name", ""),
                    data.get("full_name", ""),
                    data.get("headline", ""),
                    data.get("company", ""),
                    data.get("location", ""),
                    data.get("about", ""),
                    data.get("connected_date", ""),
                    data.get("current_title", ""),
                    data.get("experience_summary", ""),
                    data.get("education_summary", ""),
                    data.get("skills", ""),
                ),
            )
            return "inserted"
        else:
            # Update mutable fields but preserve profile_scraped data
            conn.execute(
                """
                UPDATE connections
                SET first_name         = COALESCE(NULLIF(?, ''), first_name),
                    last_name          = COALESCE(NULLIF(?, ''), last_name),
                    full_name          = COALESCE(NULLIF(?, ''), full_name),
                    headline           = COALESCE(NULLIF(?, ''), headline),
                    company            = COALESCE(NULLIF(?, ''), company),
                    location           = COALESCE(NULLIF(?, ''), location),
                    about              = COALESCE(NULLIF(?, ''), about),
                    connected_date     = COALESCE(NULLIF(?, ''), connected_date),
                    current_title      = COALESCE(NULLIF(?, ''), current_title),
                    experience_summary = COALESCE(NULLIF(?, ''), experience_summary),
                    education_summary  = COALESCE(NULLIF(?, ''), education_summary),
                    skills             = COALESCE(NULLIF(?, ''), skills),
                    scraped_at         = CURRENT_TIMESTAMP
                WHERE linkedin_url = ?
                """,
                (
                    data.get("first_name", ""),
                    data.get("last_name", ""),
                    data.get("full_name", ""),
                    data.get("headline", ""),
                    data.get("company", ""),
                    data.get("location", ""),
                    data.get("about", ""),
                    data.get("connected_date", ""),
                    data.get("current_title", ""),
                    data.get("experience_summary", ""),
                    data.get("education_summary", ""),
                    data.get("skills", ""),
                    url,
                ),
            )
            return "updated"


def update_connection_profile(db_path: str, linkedin_url: str, enrichment: dict) -> None:
    """Write deep-scraped profile fields back to an existing connection record."""
    with _connect(db_path) as conn:
        conn.execute(
            """
            UPDATE connections
            SET location           = COALESCE(NULLIF(?, ''), location),
                about              = COALESCE(NULLIF(?, ''), about),
                current_title      = COALESCE(NULLIF(?, ''), current_title),
                experience_summary = COALESCE(NULLIF(?, ''), experience_summary),
                education_summary  = COALESCE(NULLIF(?, ''), education_summary),
                skills             = COALESCE(NULLIF(?, ''), skills),
                profile_scraped    = 1,
                profile_scraped_at = CURRENT_TIMESTAMP
            WHERE linkedin_url = ?
            """,
            (
                enrichment.get("location", ""),
                enrichment.get("about", ""),
                enrichment.get("current_title", ""),
                enrichment.get("experience_summary", ""),
                enrichment.get("education_summary", ""),
                enrichment.get("skills", ""),
                linkedin_url,
            ),
        )
    logger.debug("Profile updated: %s", linkedin_url)


def get_connections_pending_profile_scrape(db_path: str, limit: int = 0) -> list[dict]:
    """Return connections that haven't been deep-scraped yet."""
    query = """
        SELECT * FROM connections
        WHERE profile_scraped = 0
        ORDER BY id ASC
    """
    params = ()
    if limit:
        query += " LIMIT ?"
        params = (limit,)
    with _connect(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def get_all_connections(db_path: str, limit: int = 0) -> list[dict]:
    """Return all connection records, newest scraped first."""
    query = "SELECT * FROM connections ORDER BY scraped_at DESC"
    params = ()
    if limit:
        query += " LIMIT ?"
        params = (limit,)
    with _connect(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def get_connections_count(db_path: str) -> dict:
    """Return summary counts for the connections table."""
    with _connect(db_path) as conn:
        total = conn.execute("SELECT COUNT(*) AS n FROM connections").fetchone()["n"]
        deep  = conn.execute(
            "SELECT COUNT(*) AS n FROM connections WHERE profile_scraped = 1"
        ).fetchone()["n"]
    return {"total": total, "deep_scraped": deep, "list_only": total - deep}


def search_connections(db_path: str, query: str, limit: int = 50) -> list[dict]:
    """Full-text search across name, headline, company, about, skills."""
    pattern = f"%{query}%"
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM connections
            WHERE full_name        LIKE ?
               OR headline         LIKE ?
               OR company          LIKE ?
               OR about            LIKE ?
               OR skills           LIKE ?
               OR current_title    LIKE ?
               OR location         LIKE ?
            ORDER BY scraped_at DESC
            LIMIT ?
            """,
            (pattern, pattern, pattern, pattern, pattern, pattern, pattern, limit),
        ).fetchall()
    return [dict(r) for r in rows]
