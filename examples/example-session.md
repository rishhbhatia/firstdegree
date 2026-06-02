# Example session

What it actually looks like to drive FirstDegree through Claude Code. This is a mocked transcript — the real interactions go faster and have a Chrome window open in the background.

---

**You:**
> I want to start a new outreach campaign. I've got a CSV of 80 agency founders I want to reach out to. The file is on my desktop, `agency-leads.csv`.

**Claude:**
> Starting a new campaign clears all existing contacts in the DB (your run history stays). Want me to go ahead?

**You:**
> yes

**Claude:**
> *Cleared contacts. Importing `~/Desktop/agency-leads.csv`…*
> Imported 76, skipped 3 duplicates, 1 invalid row (missing `company`).
>
> Current message template is:
>
> > Hi {first_name} - saw {company} featured on the Crunchbase top social media agency list, congrats. I've been talking with agency leaders about what's actually working with AI to improve team productivity. Would love to connect.
>
> 232 chars before substitution; with the longest company name in your list (`Horizon Ventures Group LLC`), it renders to 256 chars. That's under the 300 cap with room. Want to use it as-is, or rewrite?

**You:**
> use it

**Claude:**
> Running a dry-run preview…
>
> ```
> 1. Jane Doe @ Acme Corp
>    https://www.linkedin.com/in/janedoe
> 2. John Smith @ TechStart Inc
>    https://www.linkedin.com/in/johnsmith
> 3. Alice Wang @ Horizon Ventures Group LLC
>    https://www.linkedin.com/in/alicewang
> … (15 more)
> ```
>
> 18 contacts queued for today (your daily cap is 20; you've sent 0 today). Send for real?

**You:**
> go

**Claude:**
> *Running `python3 run.py`.* A Chrome window will open. Don't touch it. First run on this machine, so you'll have 3 minutes to log into LinkedIn including any 2FA — I'll wait.

*…a few minutes later…*

**Claude:**
> Run complete. 16 sent, 1 already-connected, 1 pending-invite (so 16 new + 2 skipped, 0 failed). 4 contacts remaining under today's cap.

---

The next day:

**You:**
> how did yesterday go and what's left?

**Claude:**
> Yesterday: 16 attempted, 16 succeeded, 0 failed. Status breakdown across the campaign:
>
> ```
> pending           : 58
> contacted         : 16
> already_connected : 1
> pending_invite    : 1
> ```
>
> No failures to retry. Want to run today's batch?

**You:**
> yeah but only 10 this time

**Claude:**
> Got it. `python3 run.py --dry-run --limit 10`…
>
> *…shows 10 contacts…*
>
> Send?

**You:**
> send

---

A few days later:

**You:**
> the template feels stale, let me tweak it. Drop "congrats" and add a specific question

**Claude:**
> Current template is 232 chars. Drafting an edit:
>
> > Hi {first_name} - saw {company} on the Crunchbase top social media agency list. Curious what's actually moved the needle for your team with AI productivity-wise this year. Would love to connect.
>
> That's 228 chars, renders to ~252 with the longest company name. Want to commit it?

**You:**
> yes

**Claude:**
> *Wrote `message_template.txt`.* Rendered against the next 3 pending contacts:
>
> ```
> Bob Patel  @ BlueSky AI
>   Hi Bob - saw BlueSky AI on the Crunchbase top social media agency list. Curious what's actually moved the needle for your team with AI productivity-wise this year. Would love to connect.
>
> Maria Lopez @ Lumen Creative
>   Hi Maria - saw Lumen Creative on the Crunchbase top social media agency list…
> …
> ```
>
> Looks clean. Want me to run today's batch with the new note?

---

Sample of a failure path:

**You:**
> run today

**Claude:**
> *Dry-run shows 18 contacts.* Send?

**You:**
> send

**Claude:**
> *Running…*
>
> Stopped early — session expired on contact #4. The bot caught it and aborted the loop so it didn't burn the remaining 14 contacts as failures. Delete `data/session.json` and run again; you'll get a fresh 3-minute login window. Want me to do that?

**You:**
> yes

**Claude:**
> *Deleted session, re-running.* …

---

## The point

The user types in plain English. The skill knows the workflow. The CLIs do the work. The user gets to approve every send, see every failure mode, and never has to read code to run the thing.

That's the whole shape.
