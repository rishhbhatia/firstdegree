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

## Cron / Scheduling

To run automatically on weekdays, add a cron job:

```bash
# Run at 9 AM Monday–Friday
0 9 * * 1-5 cd /path/to/linkedin_outreach && python3 run.py >> logs/cron.log 2>&1
```

Note: The browser window will open on the machine running the cron job. This requires a display (not suitable for headless servers without a virtual display like Xvfb).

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
