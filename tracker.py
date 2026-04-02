#!/usr/bin/env python3
"""
tracker.py — CLI tracker for LinkedIn Outreach Automation.

Subcommands:
    status          Show status counts
    list            List contacts by status
    logs            Show daily run history
    reset           Reset a single contact to pending
    reset-failed    Reset all failed contacts to pending
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import db


# ── ASCII table helpers ───────────────────────────────────────────────────────

def _col_widths(headers: list[str], rows: list[list]) -> list[int]:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))
    return widths


def _separator(widths: list[int]) -> str:
    return "+-" + "-+-".join("-" * w for w in widths) + "-+"


def _row_line(cells: list, widths: list[int]) -> str:
    parts = [str(c).ljust(w) for c, w in zip(cells, widths)]
    return "| " + " | ".join(parts) + " |"


def print_table(headers: list[str], rows: list[list]) -> None:
    if not rows:
        print("  (no results)")
        return
    widths = _col_widths(headers, rows)
    sep = _separator(widths)
    print(sep)
    print(_row_line(headers, widths))
    print(sep)
    for row in rows:
        print(_row_line(row, widths))
    print(sep)


def truncate(s: str, max_len: int) -> str:
    s = str(s) if s is not None else ""
    return s if len(s) <= max_len else s[: max_len - 3] + "..."


# ── Subcommands ───────────────────────────────────────────────────────────────

def cmd_status(args):
    counts = db.get_status_counts(args.db)
    print(f"\n📊 Contact Status Summary\n")
    rows = []
    status_order = [
        "pending", "contacted", "failed",
        "profile_not_found", "skipped",
        "already_connected", "pending_invite",
    ]
    for s in status_order:
        rows.append([s, counts.get(s, 0)])
    rows.append(["─" * 20, "─" * 5])
    rows.append(["TOTAL", counts.get("total", 0)])
    print_table(["Status", "Count"], rows)
    print()


def cmd_list(args):
    valid = db.VALID_STATUSES
    if args.status not in valid:
        print(f"ERROR: Invalid status {args.status!r}. Choose from: {', '.join(sorted(valid))}", file=sys.stderr)
        sys.exit(1)

    contacts = db.list_contacts_by_status(args.db, args.status, limit=args.limit)
    print(f"\n📋 Contacts with status '{args.status}' ({len(contacts)} shown)\n")

    rows = []
    for c in contacts:
        name = f"{c['first_name']} {c['last_name']}"
        url  = truncate(c["linkedin_url"], 50)
        contacted_at = c["contacted_at"] or "-"
        rows.append([c["id"], name, truncate(c["company"], 25), url, c["status"], contacted_at])

    print_table(
        ["ID", "Name", "Company", "LinkedIn URL", "Status", "Contacted At"],
        rows,
    )
    print()


def cmd_logs(args):
    logs = db.get_daily_logs(args.db, limit=args.limit)
    print(f"\n📅 Daily Run History ({len(logs)} entries)\n")
    rows = [
        [l["run_date"], l["attempted"], l["succeeded"], l["failed"], l["created_at"]]
        for l in logs
    ]
    print_table(["Date", "Attempted", "Succeeded", "Failed", "Logged At"], rows)
    print()


def cmd_reset(args):
    found = db.reset_contact(args.db, args.id)
    if found:
        print(f"✅ Contact {args.id} reset to 'pending'.")
    else:
        print(f"❌ No contact found with ID {args.id}.", file=sys.stderr)
        sys.exit(1)


def cmd_reset_failed(args):
    # Preview how many will be reset
    contacts = db.list_contacts_by_status(args.db, "failed", limit=1000)
    count = len(contacts)
    if count == 0:
        print("No failed contacts to reset.")
        return

    print(f"This will reset {count} failed contact(s) back to 'pending'.")
    answer = input("Are you sure? [y/N] ").strip().lower()
    if answer != "y":
        print("Aborted.")
        return

    n = db.reset_failed_contacts(args.db)
    print(f"✅ Reset {n} contact(s) to 'pending'.")


# ── CLI setup ─────────────────────────────────────────────────────────────────

def main():
    default_db = str(Path(__file__).parent / "data" / "contacts.db")

    parser = argparse.ArgumentParser(
        prog="tracker.py",
        description="LinkedIn Outreach — contact tracker CLI",
    )
    parser.add_argument(
        "--db",
        default=default_db,
        help=f"Path to SQLite database (default: {default_db})",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    # status
    sub.add_parser("status", help="Show status counts")

    # list
    p_list = sub.add_parser("list", help="List contacts by status")
    p_list.add_argument(
        "--status", default="pending",
        help="Filter by status (default: pending)",
    )
    p_list.add_argument("--limit", type=int, default=50, help="Max rows (default: 50)")

    # logs
    p_logs = sub.add_parser("logs", help="Show daily run history")
    p_logs.add_argument("--limit", type=int, default=30, help="Max rows (default: 30)")

    # reset
    p_reset = sub.add_parser("reset", help="Reset a contact to pending by ID")
    p_reset.add_argument("--id", type=int, required=True, help="Contact ID")

    # reset-failed
    sub.add_parser("reset-failed", help="Reset all failed contacts to pending")

    args = parser.parse_args()

    # Initialise DB (creates tables if first run)
    db.init_db(args.db)

    dispatch = {
        "status":       cmd_status,
        "list":         cmd_list,
        "logs":         cmd_logs,
        "reset":        cmd_reset,
        "reset-failed": cmd_reset_failed,
    }
    dispatch[args.command](args)


if __name__ == "__main__":
    main()
