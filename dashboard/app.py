"""
dashboard/app.py — Flask web dashboard for LinkedIn Outreach.

Routes:
    GET /           — Main dashboard (summary + daily logs + recently contacted)
    GET /contacts   — Full contact list with optional ?status= filter, paginated
    GET /template   — Current message template viewer
    GET /api/stats  — JSON stats endpoint
"""

from flask import Flask, render_template, request, jsonify
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import db

app = Flask(__name__)

DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "contacts.db"
)
TEMPLATE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "message_template.txt"
)

VALID_STATUSES = [
    "pending",
    "contacted",
    "failed",
    "skipped",
    "already_connected",
    "pending_invite",
    "profile_not_found",
]

PAGE_SIZE = 50


def _get_recently_contacted(limit=20):
    import sqlite3

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        """
        SELECT first_name, last_name, company, linkedin_url, contacted_at
        FROM contacts
        WHERE status = 'contacted'
        ORDER BY contacted_at DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def _get_contacts_paginated(status=None, page=1):
    import sqlite3

    offset = (page - 1) * PAGE_SIZE
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    if status and status in VALID_STATUSES:
        rows = conn.execute(
            """
            SELECT id, first_name, last_name, company, linkedin_url, status, contacted_at, error_msg
            FROM contacts WHERE status = ? ORDER BY id
            LIMIT ? OFFSET ?
            """,
            (status, PAGE_SIZE, offset),
        ).fetchall()
        total = conn.execute(
            "SELECT COUNT(*) AS n FROM contacts WHERE status = ?", (status,)
        ).fetchone()["n"]
    else:
        rows = conn.execute(
            """
            SELECT id, first_name, last_name, company, linkedin_url, status, contacted_at, error_msg
            FROM contacts ORDER BY id
            LIMIT ? OFFSET ?
            """,
            (PAGE_SIZE, offset),
        ).fetchall()
        total = conn.execute("SELECT COUNT(*) AS n FROM contacts").fetchone()["n"]

    conn.close()
    return [dict(r) for r in rows], total


@app.route("/")
def index():
    db.init_db(DB_PATH)
    status_counts = db.get_status_counts(DB_PATH)
    daily_logs = db.get_daily_logs(DB_PATH, limit=30)
    recently_contacted = _get_recently_contacted(limit=20)
    from datetime import date
    today = str(date.today())
    return render_template(
        "index.html",
        status_counts=status_counts,
        daily_logs=daily_logs,
        recently_contacted=recently_contacted,
        today=today,
    )


@app.route("/contacts")
def contacts():
    db.init_db(DB_PATH)
    status = request.args.get("status", "").strip()
    page = max(1, int(request.args.get("page", 1)))
    if status not in VALID_STATUSES:
        status = None

    rows, total = _get_contacts_paginated(status=status, page=page)
    total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)

    return render_template(
        "contacts.html",
        contacts=rows,
        status_filter=status or "",
        page=page,
        total=total,
        total_pages=total_pages,
        valid_statuses=VALID_STATUSES,
    )


@app.route("/template")
def template():
    content = ""
    if os.path.exists(TEMPLATE_PATH):
        with open(TEMPLATE_PATH, "r") as f:
            content = f.read()
    return render_template("template.html", content=content)


@app.route("/api/stats")
def api_stats():
    db.init_db(DB_PATH)
    status_counts = db.get_status_counts(DB_PATH)
    daily_logs = db.get_daily_logs(DB_PATH, limit=7)
    return jsonify({"status_counts": status_counts, "last_7_days": daily_logs})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
