#!/usr/bin/env python3
"""
linkedin_bot.py — Browser automation for LinkedIn connection requests.
Uses Playwright (sync API) with headed Chromium.
"""

from __future__ import annotations

import logging
import random
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright, Page, BrowserContext, TimeoutError as PWTimeout

logger = logging.getLogger(__name__)

# LinkedIn login/redirect URL fragments
LOGIN_URL_FRAGMENTS = (
    "linkedin.com/login",
    "linkedin.com/uas/login",
    "linkedin.com/checkpoint",
    "linkedin.com/authwall",
)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _is_login_page(url: str) -> bool:
    return any(frag in url for frag in LOGIN_URL_FRAGMENTS)


def _rand_sleep(lo: float, hi: float) -> None:
    time.sleep(random.uniform(lo, hi))


def _type_humanlike(page: Page, text: str) -> None:
    """Type text character by character with random delays."""
    for char in text:
        page.keyboard.type(char)
        time.sleep(random.uniform(0.05, 0.15))


def _find_button_by_text(page: Page, texts: list[str]) -> object | None:
    """Find a visible button whose trimmed inner text exactly matches one of `texts`."""
    buttons = page.query_selector_all("button")
    for btn in buttons:
        try:
            btn_text = (btn.inner_text() or "").strip()
            if btn_text in texts and btn.is_visible():
                return btn
        except Exception:
            continue
    return None


def _find_element_containing_text(page: Page, selector: str, texts: list[str]) -> object | None:
    """Find any element matching selector whose text contains one of `texts`."""
    elements = page.query_selector_all(selector)
    for el in elements:
        try:
            el_text = (el.inner_text() or "").strip()
            if any(t.lower() in el_text.lower() for t in texts) and el.is_visible():
                return el
        except Exception:
            continue
    return None


def _check_modal_error(page: Page) -> str | None:
    """Check for LinkedIn error modals after sending. Returns error text or None."""
    error_phrases = [
        "weekly invitation limit",
        "something went wrong",
        "you can't send",
        "invitation limit",
        "can't personalize",
        "unable to send",
        "reached the limit",
    ]
    try:
        body_text = page.inner_text("body").lower()
        for phrase in error_phrases:
            if phrase in body_text:
                return phrase
    except Exception:
        pass
    return None


def _countdown_sleep(seconds: float) -> None:
    """Sleep with a console countdown every 30 seconds."""
    remaining = seconds
    while remaining > 0:
        chunk = min(30, remaining)
        print(f"  ⏳ Waiting {int(remaining)}s before next request...", flush=True)
        time.sleep(chunk)
        remaining -= chunk


# ── Session management ────────────────────────────────────────────────────────

def login_if_needed(page: Page, context: BrowserContext, session_path: str) -> bool:
    """
    Navigate to LinkedIn feed. If redirected to login, wait for manual login
    then save session. Returns True if login was performed, False if session OK.
    """
    logger.info("Checking LinkedIn session...")
    page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=30000)
    _rand_sleep(2, 3)

    if not _is_login_page(page.url):
        logger.info("Session is valid. Current URL: %s", page.url)
        return False

    # Session expired or not found
    print("\n" + "=" * 60)
    print("LinkedIn session expired or not found.")
    print("Please log in manually in the browser window.")
    print("You have 3 minutes. Complete any 2FA or CAPTCHA as needed.")
    print("=" * 60 + "\n")

    deadline = time.time() + 180  # 3 minutes
    last_status_print = time.time()
    while time.time() < deadline:
        time.sleep(2)
        current_url = page.url

        # Print a status line every 10 seconds so the user knows the bot is alive
        if time.time() - last_status_print >= 10:
            remaining = int(deadline - time.time())
            print(f"  ⏳ Waiting for login... ({remaining}s remaining) Current URL: {current_url}", flush=True)
            last_status_print = time.time()

        # Primary check: URL is no longer a login page
        url_ok = not _is_login_page(current_url) and "linkedin.com" in current_url
        # Fallback: even on a checkpoint URL, if the logged-in nav is present
        # (e.g. LinkedIn's post-login /checkpoint/post-login/... page) treat as logged in
        nav_ok = False
        if not url_ok and "linkedin.com" in current_url:
            try:
                nav_ok = page.evaluate(
                    "() => !!document.querySelector('[data-control-name=\"actor_menu\"], "
                    ".global-nav__me, [aria-label=\"Me\"]')"
                )
            except Exception:
                pass
        if url_ok or nav_ok:
            print(f"✅ Login detected ({current_url}). Saving session...")
            context.storage_state(path=session_path)
            logger.info("Session saved to %s", session_path)
            return True

    print("❌ Timed out waiting for login. Exiting.")
    raise RuntimeError("LinkedIn login timed out after 3 minutes.")


# ── Core automation ───────────────────────────────────────────────────────────

def send_connection_request(page: Page, contact: dict, note_text: str) -> dict:
    """
    Navigate to a LinkedIn profile and send a connection request with a note.

    Returns a dict: {'status': str, 'error': str | None}
    Valid statuses: contacted | failed | profile_not_found | already_connected |
                    pending_invite | skipped
    """
    url = contact["linkedin_url"]
    name = f"{contact['first_name']} {contact['last_name']}"
    logger.info("Processing: %s — %s", name, url)
    print(f"\n🔗 Connecting with {name} ({contact['company']})...")

    try:
        # Navigate to profile
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        _rand_sleep(2, 4)

        # Check for session expiry during run
        if _is_login_page(page.url):
            print("Session expired. Delete data/session.json and re-run to log in again.")
            return {"status": "failed", "error": "Session expired mid-run"}

        # Check for 404 / profile not found
        page_text = page.inner_text("body")
        if any(phrase in page_text.lower() for phrase in [
            "page not found", "this page doesn't exist", "profile not available",
            "isn't available", "hmm, that page doesn't exist"
        ]):
            logger.warning("Profile not found: %s", url)
            return {"status": "profile_not_found", "error": "Profile not found"}

        # Scroll slightly to trigger profile load
        page.evaluate(f"window.scrollBy(0, {random.randint(300, 600)})")
        _rand_sleep(1, 2)

        # ── Find Connect button ─────────────────────────────────────────────
        # Search by aria-label containing the contact's name first. This avoids
        # false positives from "People you may know" sidebar cards which also
        # render "Connect" buttons (e.g. aria-label="Connect with Indi McCullough").
        # LinkedIn renders the profile-level Connect as an <a> tag on some profiles
        # (aria-label="Invite {Name} to connect") and as a <button> on others
        # (aria-label="Connect with {Name}"), so we search both.
        first_lower = contact["first_name"].lower()
        last_lower  = contact["last_name"].lower()
        connect_btn = None
        for el in page.query_selector_all("button, a, [role='button']"):
            try:
                label = (el.get_attribute("aria-label") or "").lower()
                if "connect" in label and (first_lower in label or last_lower in label) \
                        and el.is_visible():
                    connect_btn = el
                    break
            except Exception:
                continue

        if connect_btn is None:
            # Check for Pending button directly on the profile before touching the dropdown.
            # When an invite is already out, LinkedIn shows a "Pending" button in place of
            # "Connect" (visible directly on the profile, as confirmed in reference image).
            if page.query_selector("button:has-text('Pending')"):
                logger.info("Invite already pending: %s", name)
                print(f"  ℹ️  Invite already pending.")
                return {"status": "pending_invite", "error": "Invite already sent"}

            # Try "More" dropdown
            # LinkedIn changed the profile "..." button aria-label from
            # "More actions" → "More".  There is also a nav-level "More" button
            # with the same label; skip any button that lives inside <nav> or
            # <header> so we only target the profile-action "..." button.
            # NOTE: LinkedIn renders multiple "More" buttons not in nav (e.g. the
            # messaging overlay also has a "More" button). We iterate ALL candidates
            # and stop at the first one whose dropdown contains "Connect".
            more_btn = None
            more_candidates = []
            buttons = page.query_selector_all("button")
            for btn in buttons:
                try:
                    label = (btn.get_attribute("aria-label") or "").lower()
                    txt   = (btn.inner_text() or "").strip()
                    if not (("more actions" in label or label == "more" or txt == "More")
                            and btn.is_visible()):
                        continue
                    # Skip navigation / header buttons (nav-bar "More")
                    if btn.evaluate("el => !!(el.closest('nav') || el.closest('header'))"):
                        continue
                    more_candidates.append(btn)
                except Exception:
                    continue

            for candidate in more_candidates:
                logger.debug("Clicking 'More' candidate")
                try:
                    try:
                        candidate.scroll_into_view_if_needed(timeout=3000)
                    except Exception:
                        pass
                    try:
                        candidate.click(timeout=5000)
                    except PWTimeout:
                        # interop-outlet shadow DOM intercepts pointer events on the
                        # "..." button — dispatch_event fires the DOM handler directly,
                        # bypassing Playwright's pointer-event actionability check.
                        candidate.dispatch_event("click")
                except Exception as click_err:
                    # This candidate isn't clickable (wrong element, detached, etc.)
                    # Close any partially-opened menu and try the next candidate.
                    logger.debug("Could not click 'More' candidate: %s", click_err)
                    try:
                        page.keyboard.press("Escape")
                        _rand_sleep(0.3, 0.5)
                    except Exception:
                        pass
                    continue
                _rand_sleep(0.5, 1)

                # Look for Connect in the open dropdown.
                # LinkedIn renders dropdown items as [role='menuitem'] divs, not <li>.
                # We do a page-wide search for VISIBLE [role='menuitem'] elements with
                # text "Connect". Sidebar "Connect" buttons use <button> with aria-label,
                # not role='menuitem', so this is safe from false positives.
                for item in page.query_selector_all("[role='menuitem']"):
                    try:
                        item_text = (item.inner_text() or "").strip()
                        if item_text == "Connect" and item.is_visible():
                            connect_btn = item
                            break
                    except Exception:
                        continue

                if connect_btn is None:
                    # Legacy fallback: li-based dropdown selectors (older LinkedIn UI)
                    for item in page.query_selector_all(
                        "div[role='menu'] li, .artdeco-dropdown__content li, "
                        "[data-control-name='connect']"
                    ):
                        try:
                            item_text = (item.inner_text() or "").strip()
                            if item_text == "Connect" and item.is_visible():
                                # Click handler lives on the inner menuitem, not the <li>
                                inner = item.query_selector(
                                    "[role='menuitem'], [role='button'], div.artdeco-dropdown__item"
                                )
                                connect_btn = inner if (inner and inner.is_visible()) else item
                                break
                        except Exception:
                            continue

                if connect_btn is not None:
                    more_btn = candidate
                    break  # Found Connect in this dropdown — stop trying candidates

                # This dropdown didn't have Connect — close and try next candidate
                try:
                    page.keyboard.press("Escape")
                    _rand_sleep(0.3, 0.5)
                except Exception:
                    pass

        # ── Check existing relationship states ──────────────────────────────
        # If we opened the More dropdown but didn't find Connect, close it first
        # so it doesn't overlay profile buttons (Message, Pending) and cause
        # is_visible() to return False on them.
        if connect_btn is None and more_btn is not None:
            try:
                page.keyboard.press("Escape")
                _rand_sleep(0.3, 0.6)
            except Exception:
                pass

        if connect_btn is None:
            # Check for Pending
            if _find_element_containing_text(page, "button, span", ["Pending"]):
                logger.info("Invite already pending: %s", name)
                print(f"  ℹ️  Invite already pending.")
                return {"status": "pending_invite", "error": "Invite already sent"}

            # Check for already connected.
            # In new LinkedIn the "Message" CTA is an <a> tag, not a <button>.
            # A reliable indicator of 1st-degree connection is the per-profile
            # notification bell: aria-label="Manage notifications about <Name>".
            already_connected = _find_button_by_text(page, ["Message"])
            if not already_connected:
                for btn in page.query_selector_all("button"):
                    try:
                        lbl = (btn.get_attribute("aria-label") or "").lower()
                        if "notification" in lbl and (
                            first_lower in lbl or last_lower in lbl
                        ) and btn.is_visible():
                            already_connected = True
                            break
                    except Exception:
                        continue
            if already_connected:
                logger.info("Already connected: %s", name)
                print(f"  ℹ️  Already connected.")
                return {"status": "already_connected", "error": "Already connected"}

            logger.warning("Connect button not found for %s", name)
            return {"status": "skipped", "error": "Connect button not found on profile"}

        # ── Click Connect ───────────────────────────────────────────────────

        _rand_sleep(0.5, 1.5)
        logger.debug("Clicking Connect button")
        try:
            connect_btn.click(timeout=5000)
        except PWTimeout:
            # Shadow DOM overlay (interop-outlet) may intercept pointer events.
            # dispatch_event triggers the DOM click handler directly, bypassing
            # Playwright's pointer-event actionability check.
            connect_btn.dispatch_event("click")

        # Wait for the "Add a note" modal — accept either the dialog container
        # or the action buttons so we don't time out if only the dialog root
        # renders first.
        try:
            page.wait_for_selector(
                "button:has-text('Add a note'), button:has-text('Send without a note'), "
                "[role='dialog']",
                timeout=10000,
            )
            _rand_sleep(0.5, 1)
        except PWTimeout:
            logger.debug("Connect modal did not appear after clicking Connect")
            _rand_sleep(1, 2)

        # ── Handle connect modal ────────────────────────────────────────────

        # Click "Add a note" — try multiple selectors in order of specificity.
        # The modal may render the button inside a dialog element.
        add_note_btn = page.query_selector("button:has-text('Add a note')")
        if add_note_btn is None:
            # First button inside the dialog is always "Add a note"
            add_note_btn = page.query_selector("[role='dialog'] button")
        if add_note_btn is None:
            add_note_btn = _find_button_by_text(page, ["Add a note"])
        if add_note_btn is None:
            add_note_btn = _find_element_containing_text(
                page, "button, [role='button']", ["Add a note", "Add note"]
            )

        if add_note_btn:
            _rand_sleep(0.3, 0.8)
            add_note_btn.click()
            # Wait for the textarea that appears after clicking "Add a note"
            try:
                page.wait_for_selector("textarea", timeout=5000)
            except PWTimeout:
                logger.debug("Textarea did not appear after clicking 'Add a note'")
            _rand_sleep(0.3, 0.7)
        else:
            logger.warning("'Add a note' button not found — attempting to continue without note")

        # Find the note textarea — prefer one scoped inside the dialog
        textarea = page.query_selector("div[role='dialog'] textarea")
        if textarea is None:
            textarea = page.query_selector("textarea")
        if textarea is None:
            logger.warning("No textarea found in connect modal for %s", name)
            # Close any open dialog and bail
            esc_btn = _find_button_by_text(page, ["Dismiss", "Cancel", "Close"])
            if esc_btn:
                esc_btn.click()
            return {"status": "failed", "error": "Note textarea not found in modal"}

        # Click into textarea and type
        textarea.click()
        _rand_sleep(0.3, 0.7)
        _type_humanlike(page, note_text)
        _rand_sleep(0.5, 1)

        # ── Send ────────────────────────────────────────────────────────────

        # Prefer dialog-scoped Send button to avoid false match with messaging "Send"
        send_btn = None
        dialog = page.query_selector("[role='dialog']")
        if dialog:
            for btn in dialog.query_selector_all("button"):
                try:
                    if (btn.inner_text() or "").strip() in ("Send", "Send now") and btn.is_visible():
                        send_btn = btn
                        break
                except Exception:
                    continue
        if send_btn is None:
            send_btn = _find_button_by_text(page, ["Send", "Send now"])

        if send_btn is None:
            logger.error("Send button not found for %s", name)
            return {"status": "failed", "error": "Send button not found in modal"}

        _rand_sleep(0.3, 0.8)
        try:
            send_btn.click(timeout=5000)
        except PWTimeout:
            # interop-outlet shadow DOM may intercept — dispatch DOM click directly
            send_btn.dispatch_event("click")
        _rand_sleep(2, 3)

        # ── Check for error after send ──────────────────────────────────────

        error_text = _check_modal_error(page)
        if error_text:
            logger.error("Error after sending to %s: %s", name, error_text)
            return {"status": "failed", "error": f"LinkedIn error: {error_text}"}

        logger.info("✅ Connection request sent to %s", name)
        print(f"  ✅ Connection request sent!")
        return {"status": "contacted", "error": None}

    except PWTimeout as e:
        logger.error("Timeout processing %s: %s", name, e)
        return {"status": "failed", "error": f"Timeout: {e}"}
    except Exception as e:
        logger.exception("Unexpected error processing %s", name)
        return {"status": "failed", "error": str(e)}


# ── Main orchestrator ─────────────────────────────────────────────────────────

def run_outreach(
    contacts: list[dict],
    db_path: str,
    session_path: str,
    template: str,
) -> dict:
    """
    Run the full outreach session for a list of contacts.
    Returns summary dict: {attempted, succeeded, failed}
    """
    import db as db_module  # local import to avoid circular at module level

    summary = {"attempted": 0, "succeeded": 0, "failed": 0}

    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(
                headless=False,
                args=[
                    "--no-sandbox",
                    "--disable-blink-features=AutomationControlled",
                ],
            )
        except Exception as e:
            if "executable" in str(e).lower() or "chromium" in str(e).lower() or "browser" in str(e).lower():
                print("Chromium not found. Run: playwright install chromium")
                sys.exit(1)
            raise

        # Build context — load saved session if available
        ctx_kwargs = {
            "viewport": {"width": 1280, "height": 800},
            "user_agent": USER_AGENT,
            "locale": "en-US",
            "timezone_id": "America/New_York",
        }
        if Path(session_path).exists():
            logger.info("Loading saved session from %s", session_path)
            ctx_kwargs["storage_state"] = session_path

        context = browser.new_context(**ctx_kwargs)
        page = context.new_page()

        try:
            login_if_needed(page, context, session_path)

            for i, contact in enumerate(contacts):
                summary["attempted"] += 1

                note = template.format(
                    first_name=contact["first_name"],
                    company=contact["company"],
                )

                if len(note) > 300:
                    msg = (
                        f"Rendered message is {len(note)} chars (limit 300). "
                        "Shorten your template or company name for this contact."
                    )
                    logger.warning(msg)
                    print(f"  ⚠️  {msg}")
                    db_module.update_contact_status(db_path, contact["id"], "skipped", msg)
                    summary["failed"] += 1
                    continue

                result = send_connection_request(page, contact, note)
                status    = result["status"]
                error_msg = result.get("error")

                if error_msg == "Session expired mid-run":
                    raise RuntimeError("Session expired mid-run. Delete data/session.json and re-run to log in again.")

                db_module.update_contact_status(db_path, contact["id"], status, error_msg)

                if status == "contacted":
                    summary["succeeded"] += 1
                elif status in ("already_connected", "pending_invite"):
                    logger.info("Skipping count for status: %s", status)
                else:
                    summary["failed"] += 1
                    if error_msg:
                        print(f"  ⚠️  {error_msg}")

                # Wait between requests (skip after last)
                if i < len(contacts) - 1:
                    wait_secs = random.uniform(90, 180)
                    _countdown_sleep(wait_secs)

        finally:
            # Always save session state before closing
            try:
                context.storage_state(path=session_path)
                logger.info("Session saved to %s", session_path)
            except Exception as e:
                logger.warning("Could not save session: %s", e)
            context.close()
            browser.close()

    return summary
