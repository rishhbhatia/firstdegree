# LinkedIn Outreach Automation

> ⚠️ **Disclaimer:** Automating LinkedIn may violate their [User Agreement](https://www.linkedin.com/legal/user-agreement). This project is provided for **educational purposes only**. Use at your own risk. The author is not responsible for any account restrictions, bans, or other consequences resulting from its use.

---

A Python-based system that sends personalized LinkedIn connection requests from a CSV contact list, with rate limiting, session persistence, and a local SQLite tracking database.

## Features

- 🤖 Automated connection requests with personalized notes
- 🔐 Browser session persistence (login once, re-use indefinitely)
- 🛡️ Rate limiting: max 20/day, 100/week
- ⏱️ Human-like delays (90–180s between requests, randomized typing)
- 🗄️ SQLite contact tracker with full status history
- 📋 CLI tracker for managing and reviewing your pipeline
- 📝 Easy-to-edit message template

---

## Project Structure

```
linkedin_outreach/
├── run.py                  # Daily entry point
├── linkedin_bot.py         # Browser automation (Playwright)
├── import_contacts.py      # CSV importer
├── tracker.py              # CLI tracker tool
├── db.py                   # Database layer
├── message_template.txt    # Editable connection note template
├── contacts_sample.csv     # Sample CSV format
├── requirements.txt
├── data/
│   ├── contacts.db         # SQLite database (auto-created)
│   └── session.json        # Browser session (auto-created on first login)
└── logs/
    └── outreach_YYYY-MM-DD.log
```

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. Prepare your contacts CSV

Your CSV must have these exact column names:

```
first_name,last_name,company,linkedin_url
Jane,Doe,Acme Corp,https://www.linkedin.com/in/janedoe
```

### 3. Import your contacts

```bash
python3 import_contacts.py your_contacts.csv
```

Output:
```
✅ Import complete — Imported: 50 | Skipped (duplicate): 3 | Invalid: 0 | Total rows: 53
```

### 4. Edit your message template

Open `message_template.txt` and customize it. Use `{first_name}` and `{company}` as placeholders:

```
Hi {first_name}, I came across your profile and was impressed
by your work at {company}. I'd love to connect!
```

**LinkedIn limits connection notes to 300 characters.** Keep it short.

---

## Usage

### First run (login)

On first run (or when your session expires), a browser window will open. You'll see a prompt:

```
LinkedIn session expired or not found.
Please log in manually in the browser window.
You have 3 minutes. Complete any 2FA or CAPTCHA as needed.
```

Log in normally. The session is saved automatically. You won't need to log in again until the session expires (typically weeks).

### Daily run

```bash
python3 run.py
```

### Dry run (preview without sending)

```bash
python3 run.py --dry-run
```

### All CLI options

```bash
python3 run.py [OPTIONS]

  --db PATH         SQLite database path (default: data/contacts.db)
  --session PATH    Browser session file (default: data/session.json)
  --template PATH   Message template file (default: message_template.txt)
  --limit N         Max connections per run (default: 18, hard cap: 20/day)
  --dry-run         Preview contacts without sending
```

---

## Tracker CLI

### View status summary

```bash
python3 tracker.py status
```

```
+-------------------+-------+
| Status            | Count |
+-------------------+-------+
| pending           | 42    |
| contacted         | 18    |
| failed            | 2     |
| profile_not_found | 1     |
| skipped           | 0     |
| already_connected | 1     |
| pending_invite    | 0     |
+-------------------+-------+
| TOTAL             | 64    |
+-------------------+-------+
```

### List contacts by status

```bash
python3 tracker.py list --status contacted
python3 tracker.py list --status failed --limit 20
```

Available statuses: `pending`, `contacted`, `failed`, `profile_not_found`, `skipped`, `already_connected`, `pending_invite`

### View run history

```bash
python3 tracker.py logs
python3 tracker.py logs --limit 7
```

### Reset a single contact

```bash
python3 tracker.py reset --id 42
```

### Reset all failed contacts back to pending

```bash
python3 tracker.py reset-failed
```

---

## Rate Limits

| Limit      | Value            |
|------------|------------------|
| Per day    | 20 requests max  |
| Per week   | 100 requests max |
| Default batch | 18 per run    |
| Delay between requests | 90–180 seconds (random) |
| Typing speed | 50–150ms per character |

These limits are conservative by design. LinkedIn's internal thresholds are not published, but accounts sending large volumes of automated requests risk temporary or permanent restrictions.

---

## Scheduling

### macOS (launchd) — recommended

Uses a LaunchAgent so the job runs in your GUI session and can open a headed Chrome window.

```bash
# Install and activate the daily scheduler (runs at 12:00 PM)
bash scheduler/install.sh

# Check status and recent logs
bash scheduler/status.sh

# Uninstall / stop the scheduler
bash scheduler/uninstall.sh
```

Logs are written to `logs/scheduler_stdout.log` and `logs/scheduler_stderr.log`.

---

### Linux (cron)

Open your crontab with `crontab -e` and add the following line, substituting the real paths for your system:

```bash
0 12 * * * cd /path/to/linkedin-outreach && /path/to/venv/bin/python3 run.py >> logs/scheduler.log 2>&1
```

To find the correct Python path, activate your virtual environment first and then run `which python3`:

```bash
source venv/bin/activate
which python3   # e.g. /home/youruser/linkedin-outreach/venv/bin/python3
```

Notes:
- No `chmod +x` is needed — cron executes commands directly, not shell scripts.
- The browser window will open on the machine running the cron job. This requires an active display session (not suitable for headless servers without a virtual display like Xvfb).

---

### Windows (Task Scheduler)

#### Option A — Batch script (recommended)

Run the provided batch script from a Command Prompt to register the task automatically:

```bat
scheduler\install_windows.bat
```

This registers a daily task named "LinkedIn Outreach" that runs `python.exe run.py` at 12:00 PM every day.

#### Option B — GUI walkthrough

1. Open **Task Scheduler** (search "Task Scheduler" in the Start menu).
2. Click **"Create Basic Task"** in the right-hand Actions panel.
3. **Name:** `LinkedIn Outreach` — click Next.
4. **Trigger:** Daily — click Next. Set the start time to **12:00:00 PM** — click Next.
5. **Action:** Start a program — click Next.
   - **Program/script:** full path to `python.exe` (e.g. `C:\Users\you\AppData\Local\Programs\Python\Python311\python.exe`)
   - **Add arguments:** `run.py`
   - **Start in:** full path to your project folder (e.g. `C:\Users\you\linkedin-outreach`)
6. Click **Finish**.

Note: The browser window will open on the desktop of the logged-in user. The task must run in an interactive (non-hidden) session for the headed Chrome window to appear.

---

## Contact Statuses

| Status            | Meaning                                              |
|-------------------|------------------------------------------------------|
| `pending`         | Not yet contacted                                    |
| `contacted`       | Connection request sent successfully                 |
| `failed`          | Error occurred during the attempt                    |
| `profile_not_found` | LinkedIn profile URL returned 404 or was unavailable |
| `skipped`         | Connect button not found (profile may restrict it)   |
| `already_connected` | You're already connected with this person          |
| `pending_invite`  | An invite to this person is already pending          |

---

## ⚠️ LinkedIn Terms of Service

LinkedIn's [User Agreement](https://www.linkedin.com/legal/user-agreement) prohibits:
- Scraping or automating activity on the platform without permission
- Sending bulk connection requests via automated means

Using this tool may result in:
- Temporary account restrictions
- Permanent account bans
- Legal action in extreme cases

**Use responsibly. This project is for educational and personal research purposes only.**

---

## 🗂️ Connections Scraper (New Feature)

Build a local database of all your 1st-degree LinkedIn connections, including their public profile data.

### What It Collects

**List mode (fast):** Name, headline, company, profile URL, connected date
**Profile mode (slow):** Adds location, about, current title, experience, education, skills

---

### Usage

#### Step 1: Scrape your connections list

```bash
python3 scrape_connections.py
```

Scrolls through your full connections list and saves everyone to the database. Fast — a few minutes for 500+ connections.

```bash
# Limit to first 200 connections
python3 scrape_connections.py --limit 200
```

#### Step 2: Deep-scrape individual profiles (optional)

```bash
python3 scrape_connections.py --mode profiles
```

Visits each connection's profile page to enrich with location, about, experience, education, and skills. Slower — uses 8–18s delays between profiles to avoid rate limiting.

```bash
# Tighter rate limits (more cautious)
python3 scrape_connections.py --mode profiles --delay-min 20 --delay-max 35
```

#### Query your connections database

```bash
# Search by name, company, headline, skills, location
python3 scrape_connections.py --search "machine learning"
python3 scrape_connections.py --search "Toronto"
python3 scrape_connections.py --search "product manager"

# Summary stats
python3 scrape_connections.py --stats

# List all connections
python3 scrape_connections.py --list-all
```

---

### All Options

```bash
python3 scrape_connections.py [OPTIONS]

  --db PATH         SQLite database path (default: data/contacts.db)
  --session PATH    Browser session file (default: data/session.json)
  --mode            'list' (default) or 'profiles'
  --limit N         Max connections to scrape. 0 = no limit (default: 0)
  --delay-min N     Min seconds between profile visits (default: 8)
  --delay-max N     Max seconds between profile visits (default: 18)
  --search QUERY    Search stored connections and print results
  --stats           Show database summary and exit
  --list-all        Print all stored connections and exit
  --headless        Run browser headless (not recommended for first login)
```

---

### Database Schema

Connections are stored in the `connections` table alongside your outreach `contacts`. They share the same SQLite database (`data/contacts.db`).

| Column | Description |
|---|---|
| `linkedin_url` | Unique profile URL (normalised, no query params) |
| `first_name` / `last_name` / `full_name` | Parsed from profile card |
| `headline` | Job title / headline from list |
| `company` | Extracted from headline or profile card |
| `location` | City/region (profile scrape only) |
| `about` | About section text (profile scrape only) |
| `current_title` | Most recent job title (profile scrape only) |
| `experience_summary` | Top experience entries (profile scrape only) |
| `education_summary` | Education section (profile scrape only) |
| `skills` | Comma-separated skills (profile scrape only) |
| `connected_date` | "Connected X months ago" text |
| `profile_scraped` | 0 = list only, 1 = fully enriched |
| `scraped_at` | When the list entry was last updated |
| `profile_scraped_at` | When the profile was last deep-scraped |

---

### Running Tests

```bash
python3 -m pytest tests/test_connections.py -v
```

52 tests covering: DB schema, upsert/update logic, search, counts, URL normalisation, name parsing, card parsing (mocked DOM), and regression tests on existing outreach functions.

---

### ⚠️ Rate Limiting Notes

- **List scraping:** Scroll-based, low risk. Typically fine without extra delays.
- **Profile scraping:** Visit individual pages — use conservative delays (default 8–18s). LinkedIn monitors profile view velocity.
- Both modes reuse the existing `data/session.json` — no second login required.

