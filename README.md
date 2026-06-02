# FirstDegree

A personal LinkedIn outreach tool you drive through Claude Code. You describe what you want in plain English; a Claude Code skill turns that into a small Python workflow that opens a real Chrome window, sends conservatively rate-limited connection requests on your behalf, and tracks every result in a local SQLite database. You watch it happen and approve each batch before any send.

The whole thing is one user, one machine, one LinkedIn account, one campaign at a time. By design.

## What this is, in one diagram

```
You ⇄ Claude Code ⇄ Skill (SKILL.md) ⇄ Python CLIs ⇄ Playwright ⇄ Chrome ⇄ LinkedIn
                                              ↓
                                       SQLite (data/contacts.db)
```

Claude Code is the orchestrator. The skill (`.claude/skills/firstdegree/SKILL.md`) is the playbook that maps natural-language intent to CLI commands and enforces guardrails. The CLIs (`run.py`, `tracker.py`, `import_contacts.py`) do the actual work. Playwright drives a visible Chrome session you're logged into yourself.

For a longer treatment, see [`ARCHITECTURE.md`](ARCHITECTURE.md). For a sample of what the conversational UX looks like, see [`examples/example-session.md`](examples/example-session.md).

## Design constraints (read this first)

This is the part most LinkedIn automation tools either lie about or ignore. The constraints below aren't features — they're the reason this tool is shaped the way it is.

**LinkedIn's [User Agreement](https://www.linkedin.com/legal/user-agreement) prohibits automated activity without permission.** Using any automation tool, including this one, can result in temporary restrictions or permanent account bans. There's no clever framing around that. What this tool does to stay on the right side of "personal productivity tool" vs. "scraper/spammer":

- **Hard rate caps.** 20 requests per day, 100 per week, hardcoded in `run.py`. These are well below the unpublished thresholds LinkedIn appears to enforce. You can lower them with `--limit`; you can't raise them.
- **Randomized 90–180s gaps between sends.** Not tuned for throughput. Tuned for "this looks like a human."
- **Headed browser only.** Playwright launches a visible Chrome window you watch. There is a `--headless` flag for debugging selectors; using it in normal operation defeats the design.
- **Human-in-the-loop, always.** Every batch is previewed in a dry-run before the real send. You read the rendered notes, you confirm, then the bot runs. No autonomous loops.
- **One user, one account, one machine.** No proxying, no multi-account, no parallel sessions. The session file and DB are single-writer.
- **Local SQLite, no cloud.** Your LinkedIn session cookies and your contact list never leave your machine. The repo contains no API keys, no telemetry, no analytics. There's nothing to commit by accident because there's no secret to commit — auth is just a browser session in `data/session.json`, which is gitignored.
- **No bulk scraping.** The optional `connections_scraper.py` exists for personal use against your own 1st-degree network. It visits profiles at 8–18s each. That's research pace, not collection pace.

If your use case needs throughput, multiple accounts, headless servers, or sending DMs to people who already accepted you — this is the wrong tool. Stop here.

## Requirements

- macOS, Linux, or Windows
- Python 3.9+
- Google Chrome (Playwright will install Chromium for itself)
- About 5 minutes to set up
- A LinkedIn account that's yours

## Quick start

```bash
bash setup.sh
```

That installs dependencies, runs `playwright install chromium`, and initializes the database.

Then:

```bash
# 1. Import your contacts
# CSV columns required: first_name, last_name, company, linkedin_url
python3 import_contacts.py your_contacts.csv

# 2. Edit the connection note
# Placeholders: {first_name} and {company}. Keep under ~270 chars.
$EDITOR message_template.txt

# 3. Preview without sending
python3 run.py --dry-run

# 4. Send
python3 run.py
```

On first run a Chrome window opens with a 3-minute window for you to log in (including 2FA). The session is saved to `data/session.json` and reused after that.

Alternatively, run `bash start.sh` for an interactive menu that walks you through the same steps.

## Using it through Claude Code

The skill at `.claude/skills/firstdegree/SKILL.md` is loaded automatically when you start Claude Code in this directory. From there you can talk to it normally:

> *"Run today's outreach."*
> *"Show me yesterday's results."*
> *"Update my note template — drop the word 'amazing'."*
> *"What failed and why?"*
> *"Retry the failed ones."*

The skill knows the workflow, asks before sending, refuses to bypass rate limits, and reports honestly on what happened. The full text is short — worth reading.

## Daily usage (without Claude Code)

```bash
python3 run.py              # up to 18 by default
python3 run.py --limit 10   # smaller batch
python3 run.py --dry-run    # preview only
```

## Dashboard

```bash
python3 dashboard/app.py
```

Then open `http://localhost:5000`. Three pages: overview (status counts, run history, recently contacted), contacts list (filterable by status, paginated), and the current message template with a character count.

## Tracker CLI

```bash
python3 tracker.py status                  # counts by status
python3 tracker.py list --status pending   # who's queued
python3 tracker.py list --status contacted # who got sent to
python3 tracker.py logs                    # daily run history
python3 tracker.py reset-failed            # retry failures
python3 tracker.py reset --id 42           # reset one contact
```

### Status values

| Status              | Meaning                                                    |
|---------------------|------------------------------------------------------------|
| `pending`           | Not yet contacted                                          |
| `contacted`         | Connection request sent                                    |
| `failed`            | Something broke during the attempt (see `error_msg`)       |
| `profile_not_found` | URL 404'd or the profile is gone                           |
| `skipped`           | No Connect button on the profile (often privacy settings)  |
| `already_connected` | Already a 1st-degree connection                            |
| `pending_invite`    | An invite is already pending to this person                |

## Scheduler

### macOS (launchd)

```bash
bash scheduler/install.sh    # install and activate
bash scheduler/status.sh     # check job + tail recent logs
bash scheduler/uninstall.sh  # remove
```

The job is a LaunchAgent (not a LaunchDaemon) so it runs in your GUI session and can open a visible Chrome window. Default schedule is 12:00 PM daily, running `python3 run.py --limit 20`. Re-running `install.sh` re-fills the plist with the current repo path.

### Linux (cron)

Add this line to your crontab via `crontab -e`, substituting the real paths:

```bash
0 12 * * * cd /path/to/firstdegree && /path/to/venv/bin/python3 run.py >> logs/scheduler.log 2>&1
```

To find the right Python path: `source venv/bin/activate && which python3`.

Note: cron requires an active display session. Use a virtual display like Xvfb on a headless server, but think hard about whether that's actually a good idea given the design constraints above.

### Windows (Task Scheduler)

```bat
scheduler\install_windows.bat
```

Or manually: Task Scheduler → Create Basic Task → Daily at 12:00 PM → start `python.exe` with `run.py`, Start In set to the project folder.

## Configuration

Defaults live in `run.py`. Override per-run with CLI flags, or copy `config.example.yaml` to `config.yaml` for persistent settings:

```yaml
db_path: data/contacts.db
session_path: data/session.json
template_path: message_template.txt
daily_limit: 18           # hard cap of 20 still applies
run_time: "12:00"         # used by the scheduler
```

CLI flags always win over `config.yaml`.

## CSV format

```
first_name,last_name,company,linkedin_url
Jane,Doe,Acme Corp,https://www.linkedin.com/in/janedoe
```

Column names are case-insensitive. URLs are normalized (lowercased scheme/host, trailing slash stripped). Duplicates by URL are skipped on import.

## Optional: connections scraper

A separate, slower script for building a local DB of your own 1st-degree connections — useful for personal CRM-ish lookups. Reuses the same browser session.

```bash
python3 scrape_connections.py                # list mode (fast)
python3 scrape_connections.py --mode profiles # deep scrape (slow, 8–18s/profile)
python3 scrape_connections.py --stats
python3 scrape_connections.py --search "Toronto"
```

This populates a separate `connections` table and does not touch outreach contacts. Schema and full flag list live as comments in `connections_scraper.py`.

## Project layout

```
firstdegree/
├── .claude/skills/firstdegree/SKILL.md  # Agent Skill — Claude Code playbook
├── ARCHITECTURE.md                       # one-page architecture
├── examples/example-session.md           # mocked Claude Code transcript
├── run.py                                # daily entry point + rate-limit gate
├── linkedin_bot.py                       # Playwright browser automation
├── import_contacts.py                    # CSV importer
├── tracker.py                            # CLI status tool
├── db.py                                 # SQLite layer
├── connections_scraper.py                # optional 1st-degree scraper
├── scrape_connections.py                 # CLI for the scraper
├── setup_wizard.py                       # interactive first-run wizard
├── start.sh                              # interactive menu launcher
├── setup.sh                              # one-command install
├── dashboard/                            # Flask web dashboard
├── scheduler/                            # launchd + Windows/Linux scheduling
├── scripts/package.sh                    # builds a clean distributable zip
├── message_template.txt                  # editable connection note template
├── contacts_sample.csv                   # example CSV format
├── config.example.yaml                   # copy to config.yaml to override defaults
├── data/                                 # gitignored — DB + session live here
└── logs/                                 # gitignored — per-day log files
```

## Troubleshooting

**Session expired — the login window opens every run.**
Delete `data/session.json` and run again. You'll get a fresh 3-minute login window.

**Chromium not found / Playwright browser error.**
`playwright install chromium`.

**Message template too long.**
LinkedIn caps notes at 300 chars. Keep your template under ~270 to leave room for the longest first-name + company substitution. The dashboard's Template page shows a live count.

**Database is locked.**
Only one instance can run at a time. The bot and the scraper share the same session file and DB. Check for a running process (`ps aux | grep run.py`) and stop it before starting another.

**Session expired mid-run.**
The runner aborts the loop immediately on this — that's intentional. Delete `data/session.json` and re-run.

## How I think about this

A few notes on choices that aren't obvious from the code:

**Why a skill, not just a script.** The CLIs work fine on their own. The skill exists because the right interface for this kind of tool is a conversation, not a `--help`. A non-technical user shouldn't have to memorize `tracker.py list --status failed` — they should be able to say "what broke yesterday" and get an answer. The skill is what turns the CLI shape into the conversation shape.

**Why human-in-the-loop, not autonomous.** Connection requests are messages going out under your name. The cost of a wrong send isn't a stack trace — it's burning a relationship or getting your account flagged. Two human checkpoints per batch (the dry-run preview and the explicit confirm) costs you twenty seconds and removes a class of mistakes that's expensive to undo.

**Why the conservative rate limit.** I'd rather have a tool that runs every day for a year than a tool that gets your account restricted in week three. 20/day is comfortable for personal outreach in any industry I've operated in.

**Why no headless mode.** If you can't see what the tool is doing, you can't catch it doing the wrong thing. A visible Chrome window is the cheapest form of supervision available.

**What I'd change if scope grew.** None of the above. If "scope grew" meant a CRM-integrated team product or a B2B SaaS, this would not be the codebase to grow — it would be the codebase to learn from and rewrite.

## License

Source-available, single-seat. One person or one company per license, no resale, no redistribution, modifications allowed for personal use. See [`LICENSE`](LICENSE).

## A note on traction

This tool has one paid customer on [Gumroad](https://rishh2.gumroad.com/l/firstdegree). It's not a scaled product. It's a sharp personal tool that happened to be worth $X to one other person. Sharing it is mostly to show the shape of how I build agentic workflows — see [`docs/sample-brief.md`](docs/sample-brief.md) for the long version.
