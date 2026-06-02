# Architecture

FirstDegree is small on purpose: one user, one machine, one LinkedIn account, one campaign at a time. The architecture follows from that.

## The whole picture

```mermaid
flowchart LR
    User([User])
    Claude[Claude Code<br/>orchestrator]
    Skill[".claude/skills/<br/>firstdegree/SKILL.md"]
    CLIs[Python CLIs<br/>run.py / tracker.py /<br/>import_contacts.py]
    Rate{Rate-limit<br/>gate}
    Bot[linkedin_bot.py<br/>Playwright]
    Chrome[Headed Chromium<br/>visible to user]
    LinkedIn[(LinkedIn)]
    DB[(SQLite<br/>data/contacts.db)]
    Session[(Browser session<br/>data/session.json)]

    User <-->|natural language| Claude
    Claude -.reads.-> Skill
    Claude -->|invokes| CLIs
    CLIs -->|reads/writes| DB
    CLIs --> Rate
    Rate -->|under cap| Bot
    Rate -->|at cap| User
    Bot -->|launches| Chrome
    Chrome <-->|loads/saves| Session
    Chrome <-->|HTTP| LinkedIn
    Bot -->|writes status| DB
    User -.watches.-> Chrome
    User -.approves before send.-> Claude
```

## Components

**Claude Code orchestrator.** The user's interface. The user types in natural language; Claude reads the skill, decides which CLI to invoke, asks for confirmation before any send, and reports back. Claude does not call LinkedIn directly — it only runs local Python.

**The skill (`.claude/skills/firstdegree/SKILL.md`).** A self-contained playbook. Defines the workflows (start a campaign, run today's batch, retry failures, update template), maps user intent to CLI commands, and lists the non-negotiable guardrails. Loaded automatically when Claude Code starts in this project.

**Python CLIs.** Three entrypoints worth knowing:
- `run.py` — daily runner. Enforces rate limits, fetches pending contacts, hands off to the bot, logs results.
- `import_contacts.py` — CSV → SQLite, with URL normalization and dedup on `linkedin_url`.
- `tracker.py` — read-only-ish CLI for status, logs, list, reset. The dashboard (`dashboard/app.py`) is a Flask wrapper around the same DB queries.

**Rate-limit gate.** Lives in `run.py`. Before any browser activity, it checks `daily_log` and the `contacts.contacted_at` history against `DAILY_MAX=20` and `WEEKLY_MAX=100`. If at cap, the runner exits cleanly with a message — the bot never launches. The user can lower the limit per run with `--limit`; they cannot raise it past the hard caps.

**`linkedin_bot.py`.** The Playwright layer. Opens a headed Chromium window, loads the saved session if one exists, otherwise opens a 3-minute manual-login window for the user to handle 2FA. For each contact: navigates to the profile, finds the Connect button (which LinkedIn renders inconsistently — see comments in `_find_connect_button` and the "More" dropdown candidate loop), opens the "Add a note" modal, types the rendered note at human-ish keystroke speed, sends, and reads the page for error modals after submission. Random 90–180s delay between contacts. Session state is saved on exit.

**SQLite (`data/contacts.db`).** Three tables: `contacts` (the outreach targets and their per-contact status), `daily_log` (one row per `run.py` invocation, used for the rate-limit check), and `connections` (a separate table for the optional scraper). WAL journal mode so the dashboard can read while the bot writes.

**Browser session (`data/session.json`).** Playwright's `storage_state` JSON — LinkedIn cookies, local storage, etc. Reused across runs so the user doesn't reauthenticate daily. Gitignored. Never leaves the user's machine.

## Control flow for a single send

```mermaid
sequenceDiagram
    participant U as User
    participant C as Claude Code
    participant R as run.py
    participant B as linkedin_bot.py
    participant L as LinkedIn
    participant D as SQLite

    U->>C: "run today's batch"
    C->>R: python3 run.py --dry-run
    R->>D: get_pending_contacts(limit)
    R-->>C: rendered preview (no browser)
    C-->>U: shows 18 contacts + sample notes
    U->>C: "looks good, send it"
    C->>R: python3 run.py
    R->>D: check daily_log + contacted_at
    Note over R: gate: under 20/day + 100/week?
    R->>B: run_outreach(contacts, template)
    B->>L: launch Chrome, load session
    loop for each contact
        B->>L: GET profile
        B->>L: click Connect → Add note → type → Send
        B->>D: update_contact_status(id, status)
        Note over B: sleep random(90, 180s)
    end
    B-->>R: summary{attempted, succeeded, failed}
    R->>D: log_run(date, attempted, succeeded, failed)
    R-->>C: summary text
    C-->>U: "sent 16, 2 failed (session expired during #17)"
```

## Where the human shows up

Three explicit human checkpoints in every run:

1. **Before the dry-run** — the user kicked off the workflow.
2. **After the dry-run, before the real run** — the user reads the rendered notes and confirms.
3. **During the run** — the user watches the visible Chrome window. They can intervene at any time (Ctrl+C in the terminal aborts; closing the window aborts on the next step).

These exist because the system is sending messages under the user's name. The right number of human checkpoints isn't zero.

## Why these choices

- **Headed browser, not headless.** The user supervises. Headless is the wrong shape — invisible automation is exactly what LinkedIn (and most TOS regimes) treats as abuse.
- **One session file, one DB, one process.** No queueing, no parallelism. If the user wants to send 200/day to "scale" this, the answer is no — that's a different product.
- **Local SQLite, no server.** All state is in `data/`. The user can `rm -rf data/` and lose nothing of value to anyone else.
- **Conservative random delays.** 90–180s isn't tuned for throughput — it's tuned for "looks human enough that this isn't the thing that gets you flagged."
- **No retries on send.** If a send fails, it's marked `failed` and the user retries it on the next run if they want to. Silent retries on a TOS-sensitive surface are a bad idea.

## What this architecture does not support

By design:
- Multiple LinkedIn accounts.
- Bulk DMs to existing connections.
- Profile scraping at scale (the optional `connections_scraper.py` reuses the user's logged-in session and visits at 8–18s/profile — that's a personal-research pace, not a data-collection pace).
- Server-side / cloud deployment. The whole tool assumes a GUI session and a real human at the keyboard.

If a use case needs any of those, this isn't the right tool.
