#!/usr/bin/env python3
"""
import_contacts.py — Import contacts from a CSV file into the database.

Usage:
    python3 import_contacts.py contacts.csv
    python3 import_contacts.py contacts.csv --db data/contacts.db
"""

import argparse
import csv
import logging
import sys
from pathlib import Path
from urllib.parse import urlparse

import db

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = {"first_name", "last_name", "company", "linkedin_url"}


def normalize_linkedin_url(url: str) -> str:
    """Normalize a LinkedIn URL: lowercase scheme+host, strip trailing slash."""
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    parsed = urlparse(url)
    # Rebuild with lowercase scheme and host, preserve path casing
    normalized = parsed._replace(
        scheme=parsed.scheme.lower(),
        netloc=parsed.netloc.lower(),
    ).geturl()
    return normalized.rstrip("/")


def import_csv(csv_path: str, db_path: str) -> dict:
    """
    Import contacts from CSV. Returns a summary dict:
    {imported, skipped, invalid, total}
    """
    counts = {"imported": 0, "skipped": 0, "invalid": 0, "total": 0}

    try:
        with open(csv_path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)

            # Validate headers
            if reader.fieldnames is None:
                print("ERROR: CSV file appears to be empty.", file=sys.stderr)
                sys.exit(1)

            headers = {h.strip().lower() for h in reader.fieldnames}
            found_cols = ", ".join(sorted(headers))
            missing = REQUIRED_COLUMNS - headers
            if missing:
                print(
                    f"ERROR: Missing required columns: {', '.join(sorted(missing))}. "
                    f"Found: {found_cols}. "
                    f"Expected: first_name, last_name, company, linkedin_url",
                    file=sys.stderr,
                )
                sys.exit(1)

            for line_num, row in enumerate(reader, start=2):
                counts["total"] += 1

                # Extract and validate fields
                first_name   = row.get("first_name", "").strip()
                last_name    = row.get("last_name", "").strip()
                company      = row.get("company", "").strip()
                linkedin_url = row.get("linkedin_url", "").strip()

                if not all([first_name, company, linkedin_url]):
                    logger.warning("Line %d: skipping row with missing fields: %s", line_num, row)
                    counts["invalid"] += 1
                    continue

                # Normalize first (adds https:// if missing), then validate
                linkedin_url = normalize_linkedin_url(linkedin_url)
                parsed = urlparse(linkedin_url)
                if parsed.scheme not in ("http", "https") or "linkedin.com" not in parsed.netloc:
                    logger.warning(
                        "Line %d: invalid LinkedIn URL %r — skipping", line_num, linkedin_url
                    )
                    counts["invalid"] += 1
                    continue

                result = db.insert_contact(db_path, first_name, last_name, company, linkedin_url)
                if result == "inserted":
                    counts["imported"] += 1
                    logger.debug("Imported: %s %s (%s)", first_name, last_name, linkedin_url)
                else:
                    counts["skipped"] += 1
                    logger.debug("Skipped duplicate: %s", linkedin_url)

    except FileNotFoundError:
        print(f"ERROR: File not found: {csv_path}", file=sys.stderr)
        sys.exit(1)

    return counts


def main():
    parser = argparse.ArgumentParser(
        description="Import contacts from CSV into the outreach database."
    )
    parser.add_argument("csv_file", help="Path to the CSV file")
    parser.add_argument(
        "--db",
        default=str(Path(__file__).parent / "data" / "contacts.db"),
        help="Path to the SQLite database (default: data/contacts.db)",
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true", help="Enable verbose logging"
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="%(levelname)s: %(message)s",
    )

    db.init_db(args.db)
    counts = import_csv(args.csv_file, args.db)

    print(
        f"\n✅ Import complete — "
        f"Imported: {counts['imported']} | "
        f"Skipped (duplicate): {counts['skipped']} | "
        f"Invalid: {counts['invalid']} | "
        f"Total rows: {counts['total']}\n"
    )


if __name__ == "__main__":
    main()
