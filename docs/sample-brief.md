# Why this code sample is relevant

A one-pager for Adrian.

---

This is a personal LinkedIn outreach tool I built for myself, ship as a single-seat product on Gumroad (one sale so far), and now use to drive my own outbound. The technical interesting part is that it isn't really a script — it's an agentic workflow: a Claude Code orchestrator, a skill (`SKILL.md`) that defines the workflow and its guardrails, a small set of Python CLIs that do the work, and a Playwright-driven browser session you supervise. You talk to it in plain English ("run today's batch", "what failed yesterday?", "rewrite my note"); the skill maps that to the right CLI, asks for confirmation before any send, and reports honestly on what happened.

The shape is deliberately the same as what ChiefOfAI ships into a non-technical business: an LLM as the orchestrator, a tool layer that does the real work, a skill that captures the operating procedure including the things you must not do, and a human checkpoint at every decision that matters. The thing that turns a Python script into a system a non-technical person can run is the skill — not the code. That's the part of the codebase I'd point at first.

The other things worth a look:

- **Honest framing of the LinkedIn-TOS problem** in the README's "Design constraints" section — conservative rate caps, headed browser, human-in-the-loop, no bulk anything. The cost of getting that framing wrong is account bans, so I tried to get it right rather than waving it away.
- **Browser-automation resilience** in `linkedin_bot.py` — the Connect-button candidate loop, shadow-DOM `dispatch_event` fallback, profile-relationship state detection (pending invite, already connected, no Connect button). LinkedIn's DOM changes every quarter; the comments document why each fallback exists.
- **Boring, correct data layer** — `db.py` with WAL mode so the dashboard can read while the bot writes, clear status vocabulary, idempotent upserts in the scraper.

What I wouldn't claim: this is a scaled product, a team tool, or anything approaching a SaaS. It's a sharp personal tool with one paying customer. The reason I think it's worth showing is the shape, not the scale.

Happy to walk through any of it on a call.
