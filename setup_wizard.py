#!/usr/bin/env python3
"""
setup_wizard.py — Interactive first-run wizard for LinkedIn Outreach Automation.

Walks a new user through the full setup: DB init, CSV import, template review,
dry-run preview, and optional immediate launch.

Usage:
    python3 setup_wizard.py
"""

import subprocess
import sys
from pathlib import Path

# ── Paths ──────────────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).parent
DB_PATH = str(BASE_DIR / "data" / "contacts.db")
TEMPLATE_PATH = str(BASE_DIR / "message_template.txt")

# ── Helpers ────────────────────────────────────────────────────────────────────


def print_banner():
    print()
    print("=" * 60)
    print("  LinkedIn Outreach — First-Run Setup Wizard")
    print("=" * 60)
    print()
    print("  This wizard will walk you through:")
    print("    1. Initialising the database")
    print("    2. Importing your contacts CSV")
    print("    3. Reviewing your message template")
    print("    4. Previewing rendered messages")
    print("    5. Launching the outreach run")
    print()
    print("=" * 60)
    print()


def step_header(n: int, title: str):
    print(f"\n--- Step {n}: {title} ---\n")


def confirm(prompt: str, default: bool = False) -> bool:
    """Prompt the user for a yes/no answer. Returns True for yes."""
    suffix = "[Y/n]" if default else "[y/N]"
    while True:
        raw = input(f"{prompt} {suffix}: ").strip().lower()
        if raw == "":
            return default
        if raw in ("y", "yes"):
            return True
        if raw in ("n", "no"):
            return False
        print("  Please enter 'y' or 'n'.")


# ── Step 1: DB init ────────────────────────────────────────────────────────────


def step_init_db():
    step_header(1, "Database Initialisation")
    import db

    db_file = Path(DB_PATH)
    if db_file.exists():
        print(f"  Database already exists at: {DB_PATH}")
        print("  Skipping creation — existing data will be preserved.")
    else:
        print(f"  Creating new database at: {DB_PATH}")
        db.init_db(DB_PATH)
        print("  Database created successfully.")


# ── Step 2: CSV import ─────────────────────────────────────────────────────────


def step_import_csv():
    step_header(2, "Import Contacts CSV")
    import db
    from import_contacts import import_csv

    print("  Required CSV columns: first_name, last_name, company, linkedin_url")
    print()

    while True:
        csv_input = input("  Enter path to your CSV file: ").strip()
        if not csv_input:
            print("  Path cannot be empty. Please try again.")
            continue

        csv_path = Path(csv_input).expanduser()
        if not csv_path.exists():
            print(f"  ERROR: File not found: {csv_path}")
            retry = confirm("  Try a different path?", default=True)
            if not retry:
                print("\n  Skipping CSV import. You can import later with:")
                print("    python3 import_contacts.py your_contacts.csv")
                return
            continue

        break

    print(f"\n  Importing from: {csv_path}")
    counts = import_csv(str(csv_path), DB_PATH)

    print()
    print(f"  Import complete:")
    print(f"    Imported  : {counts['imported']}")
    print(f"    Skipped   : {counts['skipped']}  (duplicates)")
    print(f"    Invalid   : {counts['invalid']}  (bad rows)")
    print(f"    Total rows: {counts['total']}")

    if counts["imported"] == 0:
        print("\n  WARNING: No new contacts were imported.")
        print("  Check that your CSV has the required columns and valid LinkedIn URLs.")


# ── Step 3: Template review ────────────────────────────────────────────────────


def step_review_template():
    step_header(3, "Message Template")

    template_file = Path(TEMPLATE_PATH)
    if not template_file.exists():
        print(f"  WARNING: Template file not found at {TEMPLATE_PATH}")
        print("  Creating a default template — please edit it before running.")
        default = "Hi {first_name} - I came across {company} and was impressed. Would love to connect and share ideas."
        template_file.write_text(default + "\n", encoding="utf-8")
        print(f"  Default template written to {TEMPLATE_PATH}")

    template = template_file.read_text(encoding="utf-8").strip()

    print("  Current message template:")
    print()
    print("  " + "-" * 56)
    for line in template.splitlines():
        print(f"  {line}")
    print("  " + "-" * 56)
    print()
    print(f"  Character count: {len(template)}/270 recommended (LinkedIn cap ~300)")
    print()
    print("  Placeholders:")
    print("    {first_name} — replaced with the contact's first name")
    print("    {company}    — replaced with the contact's company name")
    print()

    missing = []
    if "{first_name}" not in template:
        missing.append("{first_name}")
    if "{company}" not in template:
        missing.append("{company}")
    if missing:
        print(f"  WARNING: Template is missing placeholder(s): {', '.join(missing)}")
        print("  Both {first_name} and {company} are required for personalisation.")
        print()

    print("  To customise this template, open it in your text editor:")
    print(f"    open {TEMPLATE_PATH}")
    print()
    input("  Press Enter when you are happy with the template... ")

    # Re-read after potential edits
    template = template_file.read_text(encoding="utf-8").strip()
    char_count = len(template)
    print()
    print(f"  Template length: {char_count} characters", end="")
    if char_count > 300:
        print("  -- WARNING: over 300 chars (LinkedIn hard cap — message may be truncated!)")
    elif char_count > 270:
        print("  -- WARNING: over 270 chars (recommended limit is 270)")
    else:
        print("  -- OK")

    return template


# ── Step 4: Dry-run preview ────────────────────────────────────────────────────


def step_dry_run_preview(template: str):
    step_header(4, "Message Preview (first 5 contacts)")
    import db

    contacts = db.get_pending_contacts(DB_PATH, limit=5)

    if not contacts:
        print("  No pending contacts found in the database.")
        print("  Make sure you imported your CSV in Step 2.")
        return

    print(f"  Showing up to 5 of your pending contacts with rendered messages:\n")

    for i, c in enumerate(contacts, 1):
        first_name = c["first_name"]
        company = c["company"]
        try:
            message = template.format(first_name=first_name, company=company)
        except KeyError as e:
            message = f"[Template error: missing placeholder {e}]"

        print(f"  {i}. {first_name} {c['last_name']} @ {company}")
        print(f"     URL     : {c['linkedin_url']}")
        print(f"     Message : {message}")
        print(f"     Length  : {len(message)} chars")
        print()


# ── Step 5: Launch or exit ─────────────────────────────────────────────────────


def step_launch():
    step_header(5, "Ready to Send?")

    print("  When you run the outreach bot, a Chrome window will open.")
    print("  On first run you will have 3 minutes to log in to LinkedIn.")
    print("  Do NOT touch the browser while the bot is running.")
    print()

    go = confirm("  Ready to start the outreach run now?", default=False)

    if go:
        print()
        print("  Launching: python3 run.py")
        print("  (Press Ctrl+C at any time to abort)")
        print()
        result = subprocess.run([sys.executable, str(BASE_DIR / "run.py")])
        if result.returncode != 0:
            print(f"\n  Run exited with code {result.returncode}.")
    else:
        print()
        print("  No problem! When you are ready, start the run with:")
        print()
        print("    python3 run.py              # send up to 18 connection requests")
        print("    python3 run.py --limit 5    # smaller batch for testing")
        print("    python3 run.py --dry-run    # preview again without sending")
        print()


# ── Step 6: Scheduler info ─────────────────────────────────────────────────────


def step_scheduler_info():
    step_header(6, "Automate with the Daily Scheduler (macOS)")

    print("  To have the bot run automatically every day at noon:")
    print()
    print("    bash scheduler/install.sh     # install and activate")
    print("    bash scheduler/status.sh      # check if running + view logs")
    print("    bash scheduler/uninstall.sh   # remove the scheduler")
    print()
    print("  The scheduler runs 'python3 run.py --limit 20' at 12:00 PM daily.")
    print("  Logs are written to logs/scheduler_stdout.log and logs/scheduler_stderr.log")
    print()


# ── Main ───────────────────────────────────────────────────────────────────────


def main():
    print_banner()

    try:
        step_init_db()
        step_import_csv()
        template = step_review_template()
        step_dry_run_preview(template)
        step_launch()
        step_scheduler_info()

        print("=" * 60)
        print("  Setup complete. Good luck with your outreach!")
        print("=" * 60)
        print()

    except KeyboardInterrupt:
        print("\n\n  Wizard interrupted. You can re-run it at any time:")
        print("    python3 setup_wizard.py")
        print()
        sys.exit(0)


if __name__ == "__main__":
    main()
