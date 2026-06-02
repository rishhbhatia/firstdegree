# Gumroad product page — proposed copy

Drop-in copy for [rishh2.gumroad.com/l/firstdegree](https://rishh2.gumroad.com/l/firstdegree). Honest, no fluff, calibrated to the actual product. Use as much or as little as you want.

---

## Title
**FirstDegree — LinkedIn outreach you can actually leave alone**

## Subtitle
A small Python tool you drive through Claude Code. Sends personalized connection requests from a CSV, opens a real Chrome window, respects conservative rate limits, tracks everything in a local SQLite database. Single user, single seat, no cloud.

## Price
*(your call — suggest $29 or $49, source-available + private repo access)*

---

## What you get

- The full source — Python + Playwright, Flask dashboard, SQLite, launchd / cron / Windows Task Scheduler hooks, an interactive setup wizard.
- A Claude Code skill (`SKILL.md`) that turns the CLI into a conversation. You say *"run today's outreach"* or *"what failed yesterday?"* and it does the right thing, with confirmation before any send.
- An invite to the private GitHub repo so you get future updates.
- Single-seat source-available license. Use it for your own outreach. Don't resell it.

## Who it's for

You're doing your own outbound on LinkedIn — selling to founders, recruiting, fundraising, business development, whatever. You have a list of 20–500 people. You want personalized sends, not blasted-out garbage. You're comfortable opening a terminal and running a command. You have, or are willing to install, Claude Code (Anthropic's CLI).

If you're a 100-person sales team, this isn't your tool. If you want a hosted SaaS that runs in the cloud while you sleep, this isn't your tool either. Read on if you want a sharp personal tool you actually understand and control.

## What it does

1. Import a CSV of leads (`first_name`, `last_name`, `company`, `linkedin_url`).
2. Write a short connection note with `{first_name}` and `{company}` placeholders.
3. Run a dry-run to preview the rendered notes.
4. Confirm and send. A real Chrome window opens. You log in once. The tool sends up to 18 a day (hard cap 20), with random 90–180s gaps between sends.
5. Status of every contact tracked in SQLite. Web dashboard included. CLI tracker included. Retry the ones that failed with one command.

## What it doesn't do

- No headless mode for production runs.
- No multi-account, no proxies, no scaling.
- No mass DMs to existing connections.
- No data sent anywhere — your LinkedIn session stays on your machine.
- No "100 invites/day" mode. The 20/day cap is hardcoded for a reason.

## Requirements

- macOS, Linux, or Windows.
- Python 3.9+.
- Google Chrome installed.
- A LinkedIn account that's yours.
- Comfortable running one bash command (`bash setup.sh`).
- Optional but recommended: [Claude Code](https://www.anthropic.com/claude-code) for the conversational interface.

## Setup difficulty

About 5 minutes if Python's already installed. The setup script handles dependencies, Playwright, and database init. There's an interactive wizard for first-time use if you don't want to read the README.

## A note on LinkedIn

LinkedIn's User Agreement prohibits automated activity. Using this tool — or any automation tool — can result in temporary restrictions or a permanent ban. The reason the rate limits are so conservative is to keep this firmly in "personal productivity tool" territory rather than "scraper that gets you flagged." That said, you're using it at your own risk. No warranty.

## Refunds

If you bought it, set it up, and it doesn't work on your system, I'll refund you. Email me. If you bought it expecting a hosted SaaS or a bulk-blast platform, please refund yourself rather than complaining about what it isn't — I tried to make that clear above.

## Support

Source is yours to read and modify. I'll respond to email when I can, no SLA. If you want hands-on setup help, mention it when you buy and I'll send a calendar link.

---

*One sale so far. If you're the second, you're early. Reach out if anything's unclear before you click buy.*
