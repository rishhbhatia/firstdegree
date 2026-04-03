# Ship-Ready Feature List

Features needed to turn this into something a developer can buy, install, and run in under 10 minutes.
Each item is scoped to the minimum needed — no scope creep.

---

## 1. One-Command Setup Script
**Priority:** P0
**Status:** complete

### Goal
A single `bash setup.sh` that takes a fresh machine from nothing to ready-to-run.

### What it does
1. Checks Python 3.9+ is installed — exits with a helpful message if not
2. Creates and activates a `venv`
3. Runs `pip install -r requirements.txt`
4. Runs `playwright install chromium`
5. Creates `data/` and `logs/` directories
6. Initializes the SQLite DB (`python3 -c "import db; db.init_db('data/contacts.db')"`)
7. Prints a "you're ready" summary with the next steps (import CSV, edit template, run)

### Why
Right now setup is 4 separate commands scattered across the README. A buyer shouldn't have to read docs to get started.

---

## 2. Release Packager
**Priority:** P0
**Status:** complete

### Goal
A `scripts/package.sh` that produces a clean, distributable `.zip` ready to upload to Gumroad.

### What it does
1. Strips out: `venv/`, `__pycache__/`, `data/`, `logs/`, `.git/`, `*.pyc`, `.DS_Store`, `reference_images/`, `results.csv`, `test_bot.py`, `fix.md`
2. Keeps: all `.py` files, `requirements.txt`, `message_template.txt`, `contacts_sample.csv`, `scheduler/`, `dashboard/`, `README.md`, `LICENSE`, `data/.gitkeep`, `logs/.gitkeep`
3. Outputs `linkedin-outreach-v{VERSION}.zip` in the project root

### Why
Manually zipping and forgetting to strip `data/session.json` (your LinkedIn session) is a real risk. This script makes distribution safe and repeatable.

---

## 3. LICENSE File
**Priority:** P0
**Status:** complete

### Goal
Add a `LICENSE` file to the repo root. Use a simple commercial license.

### What to add
A plain-English license that says:
- One person/company can use this for their own outreach
- They cannot resell or redistribute it
- No warranty

Two options:
- Write a simple custom license (2–3 paragraphs)
- Use a standard source-available license (BSL 1.1 or similar)

### Why
Without a license, a buyer doesn't know what they're allowed to do with it. It also signals professionalism.

---

## 4. VERSION File
**Priority:** P0
**Status:** complete

### Goal
A plain `VERSION` file in the repo root (e.g. `1.0.0`). Referenced by the release packager to name the zip and by `run.py` to print on startup.

---

## 5. Config File Support
**Priority:** P1
**Status:** complete

### Goal
A `config.yaml` (or `config.ini`) for user settings so buyers don't have to pass CLI flags every time.

### What to configure
```yaml
db_path: data/contacts.db
session_path: data/session.json
template_path: message_template.txt
daily_limit: 18
run_time: "12:00"   # for scheduler reference
```

### Behavior
- `run.py` reads `config.yaml` if it exists, uses those as defaults
- CLI flags still override config values
- Ship a `config.example.yaml` that buyers copy to `config.yaml`

### Why
Right now every option is a CLI flag. Power users are fine, but most buyers will just want to set it once.

---

## 6. First-Run Wizard
**Priority:** P1
**Status:** complete

### Goal
An interactive `python3 setup_wizard.py` that walks a new user through the full setup end-to-end.

### Steps
1. Checks DB, creates it if missing
2. Prompts for their CSV file path, imports it, prints import summary
3. Opens `message_template.txt` in their default editor (or prints it inline with instructions)
4. Validates template length (warns if >270 chars)
5. Runs a dry run and shows the first 5 contacts
6. Asks "Ready to send? [y/N]" — runs `run.py` if yes
7. Prints scheduler install instructions at the end

### Why
Eliminates the "I bought it, now what?" confusion. Most drop-off happens in the first 10 minutes.

---

## 7. Cross-Platform Scheduler Docs
**Priority:** P1
**Status:** pending

### Goal
Document scheduler setup for Linux and Windows in the README, since `scheduler/install.sh` is macOS-only (launchd).

### What to add to README
**Linux (cron):**
```bash
crontab -e
# Add: 0 12 * * * cd /path/to/linkedin-outreach && python3 run.py
```

**Windows (Task Scheduler):**
- Step-by-step instructions (no script needed, just GUI walkthrough)
- Or a `scheduler/install_windows.bat` if you want to script it

### Why
A significant chunk of developer buyers will be on Linux or Windows. Without this, the scheduler feature is dead for them.

---

## 8. Better Error Messages
**Priority:** P1
**Status:** pending

### Goal
When something goes wrong, tell the user exactly how to fix it. Audit the most common failure modes and add recovery instructions.

### Known failure modes to improve
- **Session expired mid-run:** currently just errors out. Should print: "Session expired. Delete `data/session.json` and re-run to log in again."
- **Chrome not installed:** Playwright throws a cryptic error. Should print: "Chromium not found. Run: `playwright install chromium`"
- **CSV missing required columns:** already has validation, but the error message should show which columns were found vs. expected
- **Template over 300 chars:** currently just a warning. Should show char count and where to trim.
- **DB locked:** SQLite throws a generic error if two instances run simultaneously. Should print: "Database is locked — another instance may be running."

---

## 9. README Refresh
**Priority:** P1
**Status:** pending

### Goal
Rewrite the README to feel like a product page, not developer docs.

### Changes
- Move the "what it does" section to the top with a 1-paragraph pitch
- Add a screenshot or GIF of the bot running (or at minimum the dashboard)
- Replace the cron section with the launchd scheduler (`bash scheduler/install.sh`)
- Add the dashboard section (`python3 dashboard/app.py` → `http://localhost:5000`)
- Add a "Requirements" section (macOS/Linux, Python 3.9+, Chrome installed)
- Add a "Troubleshooting" section covering the common errors from feature #8
- Move the ToS disclaimer to the bottom (it doesn't need to be at the top)

---

## 10. Automated Dry-Run on Import
**Priority:** P2
**Status:** pending

### Goal
After `import_contacts.py` runs successfully, automatically print a preview of the first 3 contacts as they would appear in a connection request (name, company, rendered message). No separate dry-run step needed.

### Why
Catches template issues (wrong name, message too long, missing placeholders) immediately after import, before the user runs the bot.

---

## 11. Rate Limit Config (Relaxable)
**Priority:** P2
**Status:** pending

### Goal
Move `DAILY_MAX` and `WEEKLY_MAX` out of `run.py` and into `config.yaml` so power users can adjust them.

### Behavior
- Keep 20/day and 100/week as defaults
- Add a comment in `config.example.yaml` warning about LinkedIn ban risk if increased
- Don't expose this in the first-run wizard — it's an advanced setting

### Why
Some buyers will want to push higher limits. Currently they'd need to edit source code.

---
