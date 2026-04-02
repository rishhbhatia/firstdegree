# LinkedIn Outreach — Claude Code Instructions

## What this project is

A Python + Playwright automation system that sends personalized LinkedIn connection requests from a CSV contact list, with rate limiting, session persistence, and a contact status tracker.

## Key files

| File | Purpose |
|------|---------|
| `run.py` | Daily outreach runner — rate-limited entry point |
| `linkedin_bot.py` | Playwright browser automation (headed Chrome) |
| `import_contacts.py` | Import contacts from CSV into DB |
| `tracker.py` | CLI to inspect contact statuses and logs |
| `db.py` | SQLite abstraction (contacts, daily_log, connections tables) |
| `connections_scraper.py` | Scrape your existing 1st-degree connections |
| `scrape_connections.py` | CLI for connections scraper |
| `message_template.txt` | Connection note template — edit this for each campaign |
| `data/contacts.db` | SQLite DB (gitignored) |
| `data/session.json` | Playwright browser session (gitignored) |

## Database schema

**`contacts`** — outreach targets
- `status`: `pending` → `contacted` / `failed` / `skipped` / `already_connected` / `pending_invite` / `profile_not_found`

**`daily_log`** — run history (rate limit tracking)

**`connections`** — your 1st-degree LinkedIn network (separate from outreach)

## Running a campaign

### Start a new campaign from scratch

```bash
# 1. Clear the contacts table (preserves connections table)
rm data/contacts.db
python3 -c "import db; db.init_db('data/contacts.db')"

# 2. Import new contacts CSV
# Required columns: first_name, last_name, company, linkedin_url
python3 import_contacts.py your_contacts.csv

# 3. Edit the message template
# Edit message_template.txt — use {first_name} and {company} as placeholders
# Keep under ~270 chars (LinkedIn cap is 300)

# 4. Preview without sending
python3 run.py --dry-run

# 5. Run
python3 run.py
```

### Daily run (ongoing campaign)

```bash
python3 run.py              # runs up to 18 contacts (default limit)
python3 run.py --limit 10   # custom limit
python3 run.py --dry-run    # preview only
```

### Check status

```bash
python3 tracker.py status            # counts by status
python3 tracker.py list --status pending
python3 tracker.py list --status contacted
python3 tracker.py logs              # daily run history
python3 tracker.py reset-failed      # retry failed contacts
```

## Message template

- File: `message_template.txt`
- Placeholders: `{first_name}` and `{company}` (both required)
- Keep under ~270 characters
- Edit directly — no code changes needed
- Each campaign should have its own template — just overwrite the file before running

## CSV format

Required columns (case-insensitive):
```
first_name,last_name,company,linkedin_url
John,Smith,Acme Corp,https://www.linkedin.com/in/johnsmith
```

## Rate limits

- **20/day**, **100/week** — hard-coded in `run.py`
- 90–180 second random delay between requests
- The bot runs in a headed Chrome window (visible) — don't touch it while running

## Session management

- Browser session saved to `data/session.json`
- On first run, a 3-minute window opens for manual login/2FA
- Subsequent runs reuse the session automatically
- If the session expires, just delete `data/session.json` and re-run

## Connections scraper (separate feature)

```bash
python3 scrape_connections.py                  # scrape connections list
python3 scrape_connections.py --mode profiles  # deep-scrape profiles
python3 scrape_connections.py --stats
python3 scrape_connections.py --search "query"
```

This populates the `connections` table — it does NOT affect outreach contacts.

## Important constraints

- The bot requires a **headed browser** (not headless) — `--headless` flag exists but is not recommended
- LinkedIn's DOM changes frequently — button detection uses aria-labels and name matching for resilience
- Do not run multiple instances simultaneously — session file is shared
- The `data/` and `logs/` directories are gitignored; `data/.gitkeep` and `logs/.gitkeep` preserve them

## Scheduler (launchd — runs daily at noon)

```bash
# Install and activate the daily scheduler
bash scheduler/install.sh

# Check if the job is loaded + show recent logs
bash scheduler/status.sh

# Uninstall / stop the scheduler
bash scheduler/uninstall.sh
```

- Runs `python3 run.py --limit 20` at 12:00 PM every day
- Logs written to `logs/scheduler_stdout.log` and `logs/scheduler_stderr.log`
- The job is installed as a LaunchAgent (`~/Library/LaunchAgents/com.linkedin-outreach.daily.plist`) so it runs in your GUI session and can open a headed Chrome window
- Re-running `install.sh` updates the plist if you move the repo

## Dashboard

```bash
# Start the dashboard
python3 dashboard/app.py
# or
bash dashboard/run_dashboard.sh
```

Open `http://localhost:5000` in your browser.

**Pages:**
- `/` — Overview: status counts, daily run history, recently contacted
- `/contacts` — Full contact list with `?status=` filter and pagination
- `/template` — Current message template with character count
- `/api/stats` — JSON endpoint (status counts + last 7 days)


## Common tasks for Claude

**Swap in a new contact list:** delete the DB, re-init, re-import CSV, done.

**Change the message:** edit `message_template.txt` only — no Python changes needed.

**Retry failed contacts:** `python3 tracker.py reset-failed` — sets them back to `pending`.

**Check if a run succeeded:** `python3 tracker.py logs` shows attempted/succeeded/failed per day.

**Fix a broken selector:** look in `linkedin_bot.py` — the Connect button logic is in `_find_connect_button()` and the modal logic is in `send_connection_request()`. LinkedIn frequently changes its DOM so these may need updates.
