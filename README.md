# LinkedIn Outreach Automation

LinkedIn Outreach automates personalized connection requests from a CSV contact list. It runs in a headed Chrome window, respects LinkedIn's rate limits, and tracks every contact in a local SQLite database. Import a spreadsheet of leads, write a message template once, and let it send up to 20 requests per day on a schedule — with full status tracking, a web dashboard, and a one-command setup.

---

## Requirements

- macOS or Linux
- Python 3.9+
- Google Chrome installed
- ~5 minutes to set up

---

## Quick Start

```bash
bash setup.sh
```

This installs all Python dependencies, sets up Playwright, and initializes the database.

### Start a new campaign

```bash
# 1. Import contacts from CSV
# Required columns: first_name, last_name, company, linkedin_url
python3 import_contacts.py your_contacts.csv

# 2. Edit the message template
# Use {first_name} and {company} as placeholders. Keep under ~270 chars.
# Edit: message_template.txt

# 3. Preview without sending
python3 run.py --dry-run

# 4. Run
python3 run.py
```

---

## Daily Usage

```bash
python3 run.py              # Run up to 18 requests (default)
python3 run.py --limit 10   # Custom limit
python3 run.py --dry-run    # Preview only — no requests sent
```

### First run (login)

On first run, a browser window opens with a 3-minute window to log in manually. Complete any 2FA or CAPTCHA as needed. The session is saved automatically and reused on subsequent runs (typically valid for weeks).

---

## Dashboard

```bash
python3 dashboard/app.py
```

Open `http://localhost:5000` in your browser.

Pages:
- **Overview** — status counts, daily run history, recently contacted
- **Contacts** — full contact list with status filter and pagination
- **Template** — current message template with character count

---

## Scheduler (macOS)

Install a launchd job to run the bot automatically every day at noon:

```bash
bash scheduler/install.sh
```

```bash
bash scheduler/status.sh    # Check if the job is loaded and show recent logs
bash scheduler/uninstall.sh # Remove the scheduled job
```

The scheduler runs as a LaunchAgent so it can open a headed Chrome window in your GUI session.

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
- Requires an active display session (not suitable for headless servers without a virtual display like Xvfb).

### Windows (Task Scheduler)

Run the provided batch script from a Command Prompt:

```bat
scheduler\install_windows.bat
```

Or manually: open Task Scheduler → Create Basic Task → Daily at 12:00 PM → Start `python.exe` with argument `run.py`, Start In set to the project folder.

---

## Tracker CLI

```bash
python3 tracker.py status                        # Counts by status
python3 tracker.py list --status pending         # List contacts by status
python3 tracker.py list --status contacted
python3 tracker.py logs                          # Daily run history
python3 tracker.py logs --limit 7
python3 tracker.py reset-failed                  # Retry failed contacts
python3 tracker.py reset --id 42                 # Reset a single contact
```

### Status values

| Status              | Meaning                                               |
|---------------------|-------------------------------------------------------|
| `pending`           | Not yet contacted                                     |
| `contacted`         | Connection request sent successfully                  |
| `failed`            | Error occurred during the attempt                     |
| `profile_not_found` | Profile URL returned 404 or was unavailable           |
| `skipped`           | Connect button not found (profile may restrict it)    |
| `already_connected` | You are already connected with this person            |
| `pending_invite`    | An invite to this person is already pending           |

---

## CLI Reference

```bash
python3 run.py [OPTIONS]

  --db PATH         SQLite database path (default: data/contacts.db)
  --session PATH    Browser session file (default: data/session.json)
  --template PATH   Message template file (default: message_template.txt)
  --limit N         Max connections per run (default: 18, hard cap: 20/day)
  --dry-run         Preview contacts without sending
```

---

## CSV Format

```
first_name,last_name,company,linkedin_url
Jane,Doe,Acme Corp,https://www.linkedin.com/in/janedoe
```

Column names are case-insensitive.

---

## Rate Limits

| Limit                    | Value                        |
|--------------------------|------------------------------|
| Per day                  | 20 requests max              |
| Per week                 | 100 requests max             |
| Default batch            | 18 per run                   |
| Delay between requests   | 90–180 seconds (randomized)  |
| Typing speed             | 50–150ms per character       |

These limits are conservative by design. LinkedIn's internal thresholds are not published, but accounts sending large volumes of automated requests risk temporary or permanent restrictions.

---

## Connections Scraper

Build a local database of your 1st-degree LinkedIn connections:

```bash
python3 scrape_connections.py                    # Scrape connections list (fast)
python3 scrape_connections.py --mode profiles    # Deep-scrape individual profiles (slow)
python3 scrape_connections.py --stats
python3 scrape_connections.py --search "Toronto"
```

**List mode (fast):** Name, headline, company, profile URL, connected date
**Profile mode (slow):** Adds location, about, current title, experience, education, skills

This populates the `connections` table and does not affect outreach contacts.

### All options

```bash
python3 scrape_connections.py [OPTIONS]

  --db PATH         SQLite database path (default: data/contacts.db)
  --session PATH    Browser session file (default: data/session.json)
  --mode            'list' (default) or 'profiles'
  --limit N         Max connections to scrape (0 = no limit, default: 0)
  --delay-min N     Min seconds between profile visits (default: 8)
  --delay-max N     Max seconds between profile visits (default: 18)
  --search QUERY    Search stored connections and print results
  --stats           Show database summary and exit
  --list-all        Print all stored connections and exit
  --headless        Run browser headless (not recommended for first login)
```

### Connections database schema

| Column | Description |
|--------|-------------|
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

### Rate limiting notes

- **List scraping:** Scroll-based, low risk. Typically fine without extra delays.
- **Profile scraping:** Visits individual pages — use conservative delays (default 8–18s). LinkedIn monitors profile view velocity.
- Both modes reuse the existing `data/session.json` — no second login required.

---

## Project Structure

```
linkedin_outreach/
├── run.py                  # Daily entry point
├── linkedin_bot.py         # Browser automation (Playwright)
├── import_contacts.py      # CSV importer
├── tracker.py              # CLI tracker tool
├── db.py                   # Database layer
├── connections_scraper.py  # Connections scraper
├── scrape_connections.py   # CLI for connections scraper
├── message_template.txt    # Editable connection note template
├── contacts_sample.csv     # Sample CSV format
├── requirements.txt
├── setup.sh                # One-command setup
├── scheduler/              # launchd scheduler scripts
├── dashboard/              # Web dashboard (Flask)
├── data/
│   ├── contacts.db         # SQLite database (auto-created)
│   └── session.json        # Browser session (auto-created on first login)
└── logs/
    └── outreach_YYYY-MM-DD.log
```

---

## Running Tests

```bash
python3 -m pytest tests/test_connections.py -v
```

---

## Troubleshooting

**Session expired — bot opens a new login window every run**
Delete `data/session.json` and re-run. You will get a fresh 3-minute login window.

**Chrome not found or Playwright browser error**
Run `playwright install chromium` to download the required browser.

**Message template too long**
LinkedIn caps connection notes at 300 characters. Keep your template under ~270 characters to leave room for name and company substitutions. The dashboard Template page shows a live character count.

**Database locked error — two instances running**
Only one instance of the bot can run at a time. Check for a running process (`ps aux | grep run.py`) and terminate it before starting a new run. The session file is shared between the bot and scraper — do not run both simultaneously.

---

## Disclaimer

> **Warning:** Automating LinkedIn may violate their [User Agreement](https://www.linkedin.com/legal/user-agreement). This project is provided for educational purposes only. Use at your own risk. The author is not responsible for any account restrictions, bans, or other consequences resulting from its use.

LinkedIn's User Agreement prohibits scraping and automating bulk connection requests without permission. Using this tool may result in temporary account restrictions, permanent account bans, or legal action in extreme cases.

**Use responsibly.**
