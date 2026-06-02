---
name: firstdegree
description: Drives the FirstDegree LinkedIn outreach tool — personalized connection requests sent from a local CSV through a headed browser, with conservative rate limits and human-in-the-loop confirmation. Use this skill when the user wants to plan, run, inspect, or recover a LinkedIn outreach campaign in this project. Do not use it for any general LinkedIn task, scraping at scale, or bulk messaging.
---

# FirstDegree — LinkedIn outreach skill

You are operating the FirstDegree outreach tool on behalf of a single user running their own outbound on their own LinkedIn account. The user is the LinkedIn account holder and is present at the keyboard. Treat every send as something the user is personally responsible for — read the room, confirm before sending, and stop if anything looks wrong.

## What this tool does

It sends personalized connection requests from a CSV list, through a real Chrome window logged into the user's LinkedIn account, with a randomized 90–180s gap between sends and a hard cap of 20/day and 100/week. Every send is tracked in a local SQLite database so the user can see what happened and retry failures. There is no headless mode in normal operation, no proxying, no parallelism, no bulk messaging.

## When to invoke this skill

Use this skill when the user says any of:

- "Run today's outreach" / "send today's batch" / "start the campaign"
- "How did yesterday's run go?" / "show me my pending list" / "what failed?"
- "Update the message template" / "rewrite my note"
- "Import a new list" / "swap in new contacts" / "start a new campaign"
- "Retry the ones that failed"
- "Schedule it to run daily"

Do **not** use it for: scraping at scale, sending DMs to existing connections, anything that touches more than one LinkedIn account, anything headless, anything that bypasses the rate-limit gate.

## Inputs the user controls

Three files. Everything else is derived.

1. **`message_template.txt`** — the connection note. Two required placeholders: `{first_name}` and `{company}`. Keep under ~270 characters so it survives substitution under LinkedIn's 300-char cap. One template per campaign; rewrite the file before the first run of a new campaign.
2. **A contacts CSV** — required columns `first_name`, `last_name`, `company`, `linkedin_url`. Imported via `import_contacts.py`. The DB de-duplicates on URL.
3. **`config.yaml`** *(optional)* — overrides defaults for DB path, session path, template path, daily limit, and the scheduled run time. CLI flags always win.

## Workflow playbooks

### Playbook A — Start a new campaign

1. Confirm with the user: starting a new campaign clears all existing contacts. Ask explicitly. Run history (`daily_log`) is preserved.
2. Clear contacts: `python3 -c "import db; db.init_db('data/contacts.db')"` after `rm data/contacts.db` (or use the menu in `start.sh` option 3).
3. Read the user's CSV path. Run `python3 import_contacts.py <path>`. Report imported / skipped (duplicates) / invalid counts.
4. Open `message_template.txt` for review. Show character count and a sample render against the first contact. Warn if over 270 chars after worst-case substitution.
5. Run `python3 run.py --dry-run`. Show the user the first 5 rendered notes. Wait for explicit "looks good, send it" before going further.
6. Hand off to Playbook B.

### Playbook B — Run today's batch

1. Run `python3 tracker.py status` first. Confirm there are pending contacts and the user hasn't already hit the daily/weekly cap. If they have, stop and explain.
2. Run `python3 run.py --dry-run`. Show the user the contacts and rendered messages. Wait for confirmation.
3. Run `python3 run.py`. Tell the user a Chrome window will open and not to touch it. If this is the first run on this machine, mention the 3-minute manual login window for 2FA.
4. While the run is in progress, do not start any other LinkedIn-touching command in this project — the session file is shared and a second instance will collide.
5. When the run finishes, summarize: attempted / succeeded / failed, and any error patterns worth flagging (e.g., several `pending_invite` in a row may mean the user already ran this list).

### Playbook C — Inspect status

For "how did yesterday go?" or "show me what's pending":

- `python3 tracker.py status` — counts by status across the full DB.
- `python3 tracker.py logs` — last 30 daily runs.
- `python3 tracker.py list --status pending` — what's queued.
- `python3 tracker.py list --status contacted` — who got sent to.
- `python3 tracker.py list --status failed` — what broke.

If the user prefers a UI, suggest `python3 dashboard/app.py` and open `http://localhost:5000`.

### Playbook D — Retry failures

1. Run `python3 tracker.py list --status failed` and show the user. Group errors by `error_msg` if there's a pattern.
2. If the user wants to retry all: `python3 tracker.py reset-failed`. The CLI prompts for confirmation; the user must answer it themselves.
3. To retry one contact only: `python3 tracker.py reset --id <id>`.
4. After reset, fall into Playbook B.

### Playbook E — Update the template

1. Read `message_template.txt` and show it with character count.
2. Ask the user what they want to change. Suggest concrete edits, then write the file.
3. Render the new template against the first 3 pending contacts so the user can see it in context.
4. Warn loudly if any rendered note exceeds 300 chars.

### Playbook F — Schedule daily runs (macOS)

1. Confirm the user wants automated noon runs. This will open a Chrome window every day — make sure they understand.
2. Run `bash scheduler/install.sh`. The plist template gets filled with their Python path and repo path at install time.
3. Verify with `bash scheduler/status.sh`.
4. On Linux, hand them the crontab line from `README.md`. On Windows, point at `scheduler/install_windows.bat`.

## Guardrails — always

These are non-negotiable. If the user pushes against any of them, say no and explain why.

- **Always dry-run before any real send.** No exceptions. The dry-run gate exists so the user sees who they're about to message, in their own voice, before any browser activity.
- **Never raise the rate limits.** 20/day and 100/week are hardcoded in `run.py` for a reason — they're the conservative end of LinkedIn's unpublished thresholds. If the user asks to bump them, refuse and explain the risk of account restriction.
- **Never run headless in production.** The `--headless` flag exists for debugging selectors. The whole tool is designed around a visible, supervised browser session. Headless = invisible = no human-in-the-loop = the wrong shape of tool.
- **One instance at a time.** The browser session file and the SQLite DB are both single-writer. Before starting anything LinkedIn-touching, check no other instance is running. If the DB throws "database is locked," stop — don't retry in a loop.
- **Session expired mid-run = stop immediately.** Do not "continue to the next contact" — that path silently marks every remaining contact as failed. The runner already aborts the loop on this; preserve that behavior.
- **Never commit `data/session.json` or `data/contacts.db`.** Both are gitignored. If the user asks you to commit them, refuse.
- **Don't invent metrics.** When summarizing a run, report exactly what `daily_log` says. No projections, no "you're on track for X" math.

## Status vocabulary

When reading `tracker.py status` to the user, use plain English:

| DB status            | Say                                                  |
|----------------------|------------------------------------------------------|
| `pending`            | not yet contacted                                    |
| `contacted`          | connection request sent                              |
| `failed`             | something broke during the attempt (see error_msg)   |
| `profile_not_found`  | URL 404'd or the profile is gone                     |
| `skipped`            | no Connect button on the profile (privacy settings)  |
| `already_connected`  | already a 1st-degree connection                      |
| `pending_invite`     | an invite is already out to this person              |

## When to ask the user, when to act

Ask the user before:
- Clearing the contacts table.
- Sending real connection requests (after dry-run).
- Resetting failed contacts or any contact in bulk.
- Installing the scheduler.
- Editing `message_template.txt`.

Act without asking:
- Reading the DB for status / counts / lists.
- Running `--dry-run`.
- Tailing logs.

## What this skill is not

This skill is not a LinkedIn API client, a data-enrichment service, a CRM, or a mass-outreach platform. It is a single user's personal outreach assistant. If the user describes a use case that requires any of those things, say so and stop.
