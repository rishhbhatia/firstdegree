#!/usr/bin/env python3
"""
scrape_connections.py — CLI entry point for the LinkedIn connections scraper.

Usage
-----
  # Scrape your connections list (fast — name, headline, company, URL)
  python3 scrape_connections.py

  # Limit to first 200 connections
  python3 scrape_connections.py --limit 200

  # Deep-scrape individual profiles after collecting the list
  python3 scrape_connections.py --mode profiles

  # Deep-scrape with tighter rate limiting (20–30s between profiles)
  python3 scrape_connections.py --mode profiles --delay-min 20 --delay-max 30

  # Search your connections database
  python3 scrape_connections.py --search "machine learning"

  # Show a summary of your connections database
  python3 scrape_connections.py --stats
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date
from pathlib import Path
from typing import List

import db
import connections_scraper  # noqa: E402

# ── Defaults ──────────────────────────────────────────────────────────────────

BASE_DIR        = Path(__file__).parent
DEFAULT_DB      = str(BASE_DIR / "data" / "contacts.db")
DEFAULT_SESSION = str(BASE_DIR / "data" / "session.json")


# ── Logging ───────────────────────────────────────────────────────────────────

def setup_logging(log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    today_str = date.today().isoformat()
    log_file  = log_dir / f"connections_{today_str}.log"

    fmt     = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    datefmt = "%Y-%m-%d %H:%M:%S"

    logging.basicConfig(
        level=logging.INFO,
        format=fmt,
        datefmt=datefmt,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(str(log_file), encoding="utf-8"),
        ],
    )
    logging.info("Log file: %s", log_file)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _print_table(rows: List[dict], cols: List[str], max_col_width: int = 40) -> None:
    """Print a list of dicts as a simple ASCII table."""
    if not rows:
        print("  (no results)")
        return

    widths = {c: max(len(c), max(len(str(r.get(c, "") or "")[:max_col_width])
                                 for r in rows))
              for c in cols}
    sep   = "+-" + "-+-".join("-" * widths[c] for c in cols) + "-+"
    header = "| " + " | ".join(c.ljust(widths[c]) for c in cols) + " |"

    print(sep)
    print(header)
    print(sep)
    for row in rows:
        line = "| " + " | ".join(
            str(row.get(c, "") or "")[:max_col_width].ljust(widths[c]) for c in cols
        ) + " |"
        print(line)
    print(sep)


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Scrape and query your LinkedIn connections database."
    )
    parser.add_argument(
        "--db", default=DEFAULT_DB,
        help=f"SQLite database path (default: {DEFAULT_DB})",
    )
    parser.add_argument(
        "--session", default=DEFAULT_SESSION,
        help=f"Browser session file (default: {DEFAULT_SESSION})",
    )
    parser.add_argument(
        "--mode", choices=["list", "profiles"], default="list",
        help=(
            "Scrape mode: 'list' = connections list only (fast); "
            "'profiles' = deep-scrape individual profile pages (slow). "
            "Default: list"
        ),
    )
    parser.add_argument(
        "--limit", type=int, default=0,
        help="Max connections to scrape / profiles to enrich. 0 = no limit. Default: 0",
    )
    parser.add_argument(
        "--delay-min", type=float, default=8.0, dest="delay_min",
        help="Min seconds between profile visits in --mode profiles. Default: 8",
    )
    parser.add_argument(
        "--delay-max", type=float, default=18.0, dest="delay_max",
        help="Max seconds between profile visits in --mode profiles. Default: 18",
    )
    parser.add_argument(
        "--search", metavar="QUERY",
        help="Search your connections database and print results. No scraping.",
    )
    parser.add_argument(
        "--stats", action="store_true",
        help="Print connection database summary and exit.",
    )
    parser.add_argument(
        "--list-all", action="store_true",
        help="Print all stored connections and exit.",
    )
    parser.add_argument(
        "--headless", action="store_true",
        help="Run browser in headless mode (not recommended — login may fail).",
    )
    args = parser.parse_args()

    setup_logging(BASE_DIR / "logs")
    logger = logging.getLogger("scrape_connections")

    # Ensure DB is initialised
    db.init_db(args.db)

    # ── Read-only modes ───────────────────────────────────────────────────────

    if args.stats:
        counts = db.get_connections_count(args.db)
        print(f"\n  Connections database — {args.db}")
        print(f"  Total stored    : {counts['total']}")
        print(f"  Deep-scraped    : {counts['deep_scraped']}")
        print(f"  List-only       : {counts['list_only']}")
        sys.exit(0)

    if args.search:
        results = db.search_connections(args.db, args.search, limit=50)
        print(f"\n  Search: '{args.search}' → {len(results)} result(s)\n")
        _print_table(
            results,
            cols=["full_name", "headline", "company", "location", "linkedin_url"],
        )
        sys.exit(0)

    if args.list_all:
        all_conns = db.get_all_connections(args.db, limit=500)
        print(f"\n  Stored connections: {len(all_conns)}\n")
        _print_table(
            all_conns,
            cols=["full_name", "headline", "company", "connected_date", "linkedin_url"],
        )
        sys.exit(0)

    # ── Scrape mode ───────────────────────────────────────────────────────────

    print(f"\n{'=' * 60}")
    print(f"  LinkedIn Connections Scraper")
    print(f"  Mode    : {args.mode}")
    print(f"  Limit   : {args.limit or 'none'}")
    print(f"  DB      : {args.db}")
    print(f"  Session : {args.session}")
    if args.mode == "profiles":
        print(f"  Delay   : {args.delay_min:.0f}–{args.delay_max:.0f}s between profiles")
    print(f"{'=' * 60}\n")

    if args.mode == "profiles":
        pending = db.get_connections_pending_profile_scrape(
            args.db, limit=args.limit
        )
        if not pending:
            print("✅ No connections pending profile scrape.")
            print("   Run without --mode profiles first to populate the connections list.")
            sys.exit(0)
        print(f"  Profiles to scrape: {len(pending)}\n")

    logger.info(
        "Starting connections scrape — mode=%s limit=%d",
        args.mode, args.limit
    )

    try:
        summary = connections_scraper.run_connections_scrape(
            db_path=args.db,
            session_path=args.session,
            mode=args.mode,
            limit=args.limit,
            delay_min=args.delay_min,
            delay_max=args.delay_max,
            headless=args.headless,
        )
    except RuntimeError as e:
        logger.error("Scrape aborted: %s", e)
        print(f"\n❌ Scrape aborted: {e}")
        sys.exit(1)

    # ── Final summary ─────────────────────────────────────────────────────────

    print(f"\n{'=' * 60}")
    if args.mode == "list":
        print(f"  Connections list scrape complete")
        print(f"  Collected : {summary.get('collected', 0)}")
        print(f"  Inserted  : {summary.get('inserted', 0)}")
        print(f"  Updated   : {summary.get('updated', 0)}")
        print(f"  Skipped   : {summary.get('skipped', 0)}")
    else:
        print(f"  Profile scrape complete")
        print(f"  Updated   : {summary.get('updated', 0)}")
        print(f"  Errors    : {summary.get('errors', 0)}")

    # Show total in DB
    counts = db.get_connections_count(args.db)
    print(f"\n  Total in database : {counts['total']}")
    print(f"  Deep-scraped      : {counts['deep_scraped']}")
    print(f"{'=' * 60}\n")

    logger.info("Scrape complete — summary=%s", summary)


if __name__ == "__main__":
    main()
