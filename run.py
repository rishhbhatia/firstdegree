#!/usr/bin/env python3
"""
run.py — Daily entry point for LinkedIn Outreach Automation.

Usage:
    python3 run.py
    python3 run.py --dry-run
    python3 run.py --limit 10 --template my_template.txt
    python3 run.py --db data/contacts.db --session data/session.json
"""

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

import db
import linkedin_bot

try:
    import yaml
    _YAML_AVAILABLE = True
except ImportError:
    _YAML_AVAILABLE = False

# ── Defaults ──────────────────────────────────────────────────────────────────

BASE_DIR       = Path(__file__).parent
DEFAULT_DB      = str(BASE_DIR / "data" / "contacts.db")
DEFAULT_SESSION = str(BASE_DIR / "data" / "session.json")
DEFAULT_TEMPLATE = str(BASE_DIR / "message_template.txt")
DEFAULT_LIMIT   = 18
DAILY_MAX       = 20
WEEKLY_MAX      = 100


# ── Config loader ────────────────────────────────────────────────────────────

def load_config(config_path: str = "config.yaml") -> dict:
    """Load config.yaml if it exists; fall back to hardcoded defaults.

    Returns a dict with keys: db_path, session_path, template_path,
    daily_limit, run_time.
    """
    defaults = {
        "db_path": DEFAULT_DB,
        "session_path": DEFAULT_SESSION,
        "template_path": DEFAULT_TEMPLATE,
        "daily_limit": DEFAULT_LIMIT,
        "run_time": "12:00",
    }

    path = Path(config_path)
    if not path.exists():
        return defaults

    if not _YAML_AVAILABLE:
        print(
            f"WARNING: config.yaml found at {config_path} but PyYAML is not installed. "
            "Run: pip install pyyaml",
            file=sys.stderr,
        )
        return defaults

    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}

    # Merge loaded values over defaults
    cfg = {**defaults, **{k: v for k, v in data.items() if k in defaults and v is not None}}
    return cfg


# ── Logging setup ─────────────────────────────────────────────────────────────

def setup_logging(log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    today_str = date.today().isoformat()
    log_file  = log_dir / f"outreach_{today_str}.log"

    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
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


# ── Template loader ───────────────────────────────────────────────────────────

def load_template(template_path: str) -> str:
    path = Path(template_path)
    if not path.exists():
        print(f"ERROR: Template file not found: {template_path}", file=sys.stderr)
        sys.exit(1)
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        print(f"ERROR: Template file is empty: {template_path}", file=sys.stderr)
        sys.exit(1)
    if "{first_name}" not in text or "{company}" not in text:
        print(
            "WARNING: Template is missing {first_name} and/or {company} placeholders.",
            file=sys.stderr,
        )
    return text


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    # Pre-parse --config so we can load it before building the full parser
    pre_parser = argparse.ArgumentParser(add_help=False)
    pre_parser.add_argument("--config", default="config.yaml")
    pre_args, _ = pre_parser.parse_known_args()

    cfg = load_config(pre_args.config)

    parser = argparse.ArgumentParser(
        description="LinkedIn Outreach — daily connection request runner"
    )
    parser.add_argument(
        "--config", default="config.yaml",
        help="Path to config.yaml (default: config.yaml)",
    )
    parser.add_argument(
        "--db", default=cfg["db_path"],
        help=f"SQLite database path (default: {cfg['db_path']})",
    )
    parser.add_argument(
        "--session", default=cfg["session_path"],
        help=f"Browser session file path (default: {cfg['session_path']})",
    )
    parser.add_argument(
        "--template", default=cfg["template_path"],
        help=f"Message template file (default: {cfg['template_path']})",
    )
    parser.add_argument(
        "--limit", type=int, default=cfg["daily_limit"],
        help=f"Max connections to send in this run (default: {cfg['daily_limit']})",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Preview which contacts would be contacted without actually sending",
    )
    args = parser.parse_args()

    # Set up logging
    setup_logging(BASE_DIR / "logs")
    logger = logging.getLogger("run")

    # Print version on startup
    try:
        version = (BASE_DIR / "VERSION").read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        version = "unknown"
    print(f"LinkedIn Outreach v{version}")

    logger.info("=" * 60)
    logger.info("LinkedIn Outreach — starting run")
    logger.info("DB: %s | Session: %s | Template: %s", args.db, args.session, args.template)

    # Init DB
    db.init_db(args.db)

    # Load template
    template = load_template(args.template)
    logger.info("Template loaded (%d chars)", len(template))

    # Check template length using a worst-case sample render
    _sample = template.replace("{first_name}", "A").replace("{company}", "B")
    if len(_sample) > 300:
        _over = len(_sample) - 300
        print(
            f"ERROR: Message too long: {len(_sample)} chars (LinkedIn max is 300). "
            f"Trim {_over} characters from message_template.txt",
            file=sys.stderr,
        )
        sys.exit(1)

    # ── Rate limit checks ────────────────────────────────────────────────────

    today_str    = date.today().isoformat()
    daily_count  = db.get_daily_contacted_count(args.db, today_str)
    weekly_count = db.get_weekly_contacted_count(args.db)

    logger.info("Rate limits — today: %d/%d | this week: %d/%d",
                daily_count, DAILY_MAX, weekly_count, WEEKLY_MAX)

    if daily_count >= DAILY_MAX:
        logger.warning("Daily limit reached (%d/%d). No requests will be sent today.",
                       daily_count, DAILY_MAX)
        print(f"\n⛔ Daily limit reached ({daily_count}/{DAILY_MAX}). Try again tomorrow.")
        sys.exit(0)

    if weekly_count >= WEEKLY_MAX:
        logger.warning("Weekly limit reached (%d/%d). No requests will be sent this week.",
                       weekly_count, WEEKLY_MAX)
        print(f"\n⛔ Weekly limit reached ({weekly_count}/{WEEKLY_MAX}). Try again next week.")
        sys.exit(0)

    # Calculate how many we can still send
    can_send_today  = DAILY_MAX - daily_count
    can_send_weekly = WEEKLY_MAX - weekly_count
    effective_limit = min(args.limit, can_send_today, can_send_weekly)

    if effective_limit <= 0:
        logger.info("No capacity to send any requests. Exiting.")
        print("\n⛔ No capacity remaining for today. Exiting.")
        sys.exit(0)

    logger.info("Effective limit for this run: %d", effective_limit)

    # ── Fetch pending contacts ────────────────────────────────────────────────

    contacts = db.get_pending_contacts(args.db, effective_limit)

    if not contacts:
        logger.info("No pending contacts found. Nothing to do.")
        print("\n✅ No pending contacts to process. All done!")
        sys.exit(0)

    # ── Summary ───────────────────────────────────────────────────────────────

    print(f"\n{'=' * 60}")
    print(f"  LinkedIn Outreach — {today_str}")
    print(f"  Contacts to process : {len(contacts)}")
    print(f"  Daily  used/limit   : {daily_count}/{DAILY_MAX}")
    print(f"  Weekly used/limit   : {weekly_count}/{WEEKLY_MAX}")
    print(f"  Dry run             : {'YES' if args.dry_run else 'NO'}")
    print(f"{'=' * 60}\n")

    for i, c in enumerate(contacts, 1):
        print(f"  {i:2}. {c['first_name']} {c['last_name']} @ {c['company']}")
        print(f"      {c['linkedin_url']}")

    print()

    # ── Dry run exit ──────────────────────────────────────────────────────────

    if args.dry_run:
        print("✅ Dry run complete. No requests sent.")
        logger.info("Dry run complete — %d contacts would have been processed.", len(contacts))
        sys.exit(0)

    # ── Run outreach ──────────────────────────────────────────────────────────

    logger.info("Starting browser outreach for %d contacts...", len(contacts))

    try:
        summary = linkedin_bot.run_outreach(
            contacts=contacts,
            db_path=args.db,
            session_path=args.session,
            template=template,
        )
    except RuntimeError as e:
        logger.error("Outreach aborted: %s", e)
        print(f"\n❌ Outreach aborted: {e}")
        sys.exit(1)

    # ── Log run ───────────────────────────────────────────────────────────────

    db.log_run(
        db_path=args.db,
        run_date=today_str,
        attempted=summary["attempted"],
        succeeded=summary["succeeded"],
        failed=summary["failed"],
    )

    # ── Final summary ─────────────────────────────────────────────────────────

    print(f"\n{'=' * 60}")
    print(f"  Run complete — {today_str}")
    print(f"  Attempted : {summary['attempted']}")
    print(f"  Succeeded : {summary['succeeded']}")
    print(f"  Failed    : {summary['failed']}")
    print(f"{'=' * 60}\n")

    logger.info(
        "Run complete — attempted=%d succeeded=%d failed=%d",
        summary["attempted"], summary["succeeded"], summary["failed"],
    )


if __name__ == "__main__":
    main()
