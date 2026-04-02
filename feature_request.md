## feature request list, this is a list of features for Claude to implement

# Mode of operation:
For each of the features in the list, mark the item as pending, in-progress, completed
Create a separate git branch to work on these features, once the branch is created, add the name of the branch to the feature section so that Claude can figure it out on the next run which branch it is


# Feature list

---

## 1. Cron Scheduler
**Status:** completed
**Branch:** feature/cron-scheduler

### Goal
Schedule `run.py` to automatically kick off at noon every day and process the next 20 connections in the list — no manual intervention required.

### Implementation details

**Approach: macOS launchd plist (preferred over crontab on macOS)**

Create a launchd plist file that runs `run.py` at 12:00 PM every day. This is the native macOS scheduling mechanism and handles log output cleanly.

**Files to create:**
- `scheduler/com.linkedin-outreach.daily.plist` — the launchd job definition
- `scheduler/install.sh` — installs/activates the plist into `~/Library/LaunchAgents/`
- `scheduler/uninstall.sh` — removes the plist and unloads the job
- `scheduler/status.sh` — checks if the job is loaded and shows the last run time

**Plist structure:**
```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "...">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.linkedin-outreach.daily</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/bin/python3</string>
        <string>/Users/rishibhatia/linkedin-outreach/run.py</string>
        <string>--limit</string>
        <string>20</string>
    </array>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>12</integer>
        <key>Minute</key>
        <integer>0</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>/Users/rishibhatia/linkedin-outreach/logs/scheduler_stdout.log</string>
    <key>StandardErrorPath</key>
    <string>/Users/rishibhatia/linkedin-outreach/logs/scheduler_stderr.log</string>
    <key>WorkingDirectory</key>
    <string>/Users/rishibhatia/linkedin-outreach</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/usr/local/bin:/usr/bin:/bin</string>
    </dict>
</dict>
</plist>
```

**Key constraints to handle:**
- The bot needs a **headed browser** (visible Chrome window) — launchd jobs started via LaunchAgents (not LaunchDaemons) run in the user's GUI session and CAN open windows, so this works.
- The python3 path should be auto-detected from `which python3` in `install.sh`, not hardcoded.
- The working directory must be set so relative paths in `run.py` (e.g. `data/contacts.db`) resolve correctly.
- `install.sh` should use `launchctl load` (macOS 12 and earlier) or `launchctl bootstrap gui/$(id -u)` (macOS 13+) — detect the macOS version and use the right command.
- `status.sh` should run `launchctl list | grep linkedin-outreach` and show the last lines from `logs/scheduler_stdout.log`.

**install.sh steps:**
1. Detect python3 path with `which python3`
2. Detect the repo's absolute path with `$(cd "$(dirname "$0")/.." && pwd)`
3. Substitute the actual paths into the plist template (use `sed` or a Python script to fill in variables)
4. Copy the filled plist to `~/Library/LaunchAgents/com.linkedin-outreach.daily.plist`
5. Load with `launchctl`
6. Print confirmation with next scheduled time

**Also add to CLAUDE.md:** document the scheduler setup/teardown commands.

---

## 2. Dashboard
**Status:** completed
**Branch:** feature/dashboard

### Goal
A simple web dashboard (accessible at `http://localhost:5000`) that shows: daily campaign run history, a summary of people contacted, and the message template that was used. No authentication needed — local only.

### Implementation details

**Stack: Flask + Jinja2 HTML templates + vanilla CSS (no npm, no build step)**

**Files to create:**
- `dashboard/app.py` — Flask application
- `dashboard/templates/index.html` — main dashboard page
- `dashboard/static/style.css` — styles (clean, minimal, dark or light)
- `dashboard/run_dashboard.sh` — convenience script to start the server

**Do NOT create a new database** — read directly from `data/contacts.db` using the existing `db.py` functions.

**Pages / routes:**

`GET /` — Main dashboard with three sections:
1. **Campaign Summary** — status counts from `db.get_status_counts()`: pending, contacted, failed, skipped, already_connected, pending_invite, total
2. **Daily Run History** — table from `db.get_daily_logs(limit=30)`: date, attempted, succeeded, failed
3. **Recently Contacted** — last 20 people from `contacts` table where `status = 'contacted'`, ordered by `contacted_at DESC`: name, company, contacted_at

`GET /contacts` — Full contact list with status filter (query param `?status=contacted`), paginated 50 per page

`GET /template` — Shows the current `message_template.txt` content in a `<pre>` block

`GET /api/stats` — JSON endpoint returning status counts + last 7 days of daily_log (for potential future use)

**dashboard/app.py structure:**
```python
from flask import Flask, render_template, request, jsonify
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import db

app = Flask(__name__)
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "contacts.db")
TEMPLATE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "message_template.txt")

@app.route("/")  # main dashboard
@app.route("/contacts")  # contact list with ?status= filter
@app.route("/template")  # message template viewer
@app.route("/api/stats")  # JSON stats
```

**UI requirements:**
- No JavaScript frameworks — plain HTML + CSS only
- Mobile-friendly (use CSS flexbox/grid)
- Status badges with color coding: `contacted` = green, `pending` = grey, `failed` = red, `skipped` = yellow, `already_connected` = blue
- The daily run history table should highlight today's row
- Show total count next to each section heading
- Add a "Refresh" link in the nav (just reloads the page via `<a href="/">`)

**run_dashboard.sh:**
```bash
#!/bin/bash
cd "$(dirname "$0")/.."
python3 dashboard/app.py
```
Flask should run on `host=127.0.0.1 port=5000 debug=False`.

**Requirements:** add `flask` to a `requirements.txt` if one doesn't exist, or note it in the dashboard README section of CLAUDE.md.

**Also add to CLAUDE.md:** document `python3 dashboard/app.py` as the command to start the dashboard, and `http://localhost:5000` as the URL.

**Do not use:** Django, FastAPI, React, Vue, any frontend build tools, or any CSS frameworks that require npm.
