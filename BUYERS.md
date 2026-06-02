# For buyers

You bought FirstDegree. Here's everything you need.

## Private repo access

You get an invite to the private GitHub mirror so you receive future updates. To set it up:

1. Reply to your Gumroad receipt (or email the address on the receipt) with your GitHub username.
2. You'll get a collaborator invite within ~24 hours.
3. Accept it from your GitHub notifications.

The repo holds the same code as the zip you downloaded, plus any fixes I push when LinkedIn changes its DOM (which it does, every few months). Watch the repo if you want notifications.

## License terms (the short version)

You bought one seat. That means:

- **One person, or one company.** Use it for your own outreach, or on behalf of a single organization you work for or own.
- **No resale.** Don't sell, sublicense, share the source, or upload it anywhere public.
- **Modify for your own use.** Fork it, change it, fix it. Don't redistribute the modified version.
- **No warranty.** It works on the systems I've tested. Your mileage may vary.

The full text is in [`LICENSE`](LICENSE). It's short.

## What "source-available" means here vs. open source

This isn't OSS-licensed. You have the source, you can read it, you can change it for yourself — but you can't redistribute it. That's the trade for paying for it once instead of paying a subscription forever.

## Updates

I push fixes when LinkedIn breaks something I'm using personally. To pull updates:

```bash
git pull origin main
bash setup.sh   # safe to re-run, idempotent
```

If you forked: pull from upstream into your fork, resolve conflicts in your own time.

## What support looks like

- **Setup issues:** email me, I'll respond when I can. No SLA.
- **"It worked yesterday, now it doesn't":** check `logs/`, then check the GitHub issues for anyone else with the same error, then email me.
- **Feature requests:** I'll read them. I might not build them. This is a sharp personal tool and adding scope is how it stops being sharp.
- **Custom work:** if you want hands-on help, training, or a customized version, email and we can talk.

## What's not supported

- Multi-account setups.
- Headless / server deployments.
- Anything that involves circumventing LinkedIn's rate limits or detection.
- Bulk DMs.

These aren't "not yet" — they're "this tool isn't shaped for that, and bolting them on would make it worse." If you want any of them, this isn't the right tool and I'd rather you get a refund than be unhappy with what FirstDegree is.

## A request

If you find a bug, especially in the LinkedIn selector logic (`linkedin_bot.py` and `connections_scraper.py`), open an issue with the URL pattern and what you saw. That's the part of the codebase that ages fastest and other buyers benefit when one buyer reports a break.

## Contact

Email is in your Gumroad receipt. Subject line `firstdegree:` is appreciated for routing.

Good luck out there.
