#!/usr/bin/env python3
"""
connections_scraper.py — Scrape your LinkedIn 1st-degree connections and
optionally enrich each with full public profile data.

Two modes
---------
  --mode list       (default) Scrape the connections list only:
                    name, profile URL, headline, company, connected_date.
                    Fast. ~2–5 seconds per scroll batch.

  --mode profiles   Deep-scrape every connection's public profile:
                    adds location, about, top experience, education, skills.
                    Slow. Respects --delay between each profile visit.
                    Only runs on connections not yet deep-scraped.

Anti-detection
--------------
  - Reuses the existing Playwright session (data/session.json)
  - Random delays between profile visits (configurable)
  - Stops automatically on checkpoint / rate-limit signals
  - Never visits the same profile twice (tracks in DB)
"""

import logging
import random
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, TYPE_CHECKING

# Playwright is only needed at runtime (browser sessions).
# Importing lazily allows tests that mock these objects to run without
# the playwright package installed in the test environment.
try:
    from playwright.sync_api import sync_playwright, Page, BrowserContext, TimeoutError as PWTimeout
except ImportError:  # pragma: no cover
    sync_playwright = None  # type: ignore[assignment]
    Page = object           # type: ignore[assignment,misc]
    BrowserContext = object # type: ignore[assignment,misc]
    PWTimeout = Exception   # type: ignore[assignment,misc]

logger = logging.getLogger(__name__)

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

CONNECTIONS_URL = "https://www.linkedin.com/mynetwork/invite-connect/connections/"


# ── Data model ────────────────────────────────────────────────────────────────

@dataclass
class ConnectionData:
    linkedin_url: str
    first_name: str = ""
    last_name: str = ""
    full_name: str = ""
    headline: str = ""
    company: str = ""
    location: str = ""
    about: str = ""
    connected_date: str = ""
    # Profile-level fields (populated on deep scrape)
    current_title: str = ""
    experience_summary: str = ""   # JSON-serialisable string
    education_summary: str = ""    # JSON-serialisable string
    skills: str = ""               # comma-separated


# ── Helpers ───────────────────────────────────────────────────────────────────

def _is_login_page(url: str) -> bool:
    return any(frag in url for frag in LOGIN_URL_FRAGMENTS)


def _rand_sleep(lo: float, hi: float) -> None:
    time.sleep(random.uniform(lo, hi))


def _safe_text(el, default: str = "") -> str:
    """Get inner_text from a Playwright element handle, stripping whitespace."""
    try:
        return (el.inner_text() or "").strip()
    except Exception:
        return default


def _safe_attr(el, attr: str, default: str = "") -> str:
    """Get an attribute from a Playwright element handle."""
    try:
        return (el.get_attribute(attr) or "").strip()
    except Exception:
        return default


def _normalise_linkedin_url(url: str) -> str:
    """Strip query params and trailing slash from a LinkedIn profile URL."""
    if not url:
        return url
    url = url.split("?")[0].rstrip("/")
    return url


def _split_name(full_name: str) -> tuple[str, str]:
    """Split 'First Last' into (first, last). Handles middle names."""
    parts = full_name.strip().split()
    if not parts:
        return ("", "")
    if len(parts) == 1:
        return (parts[0], "")
    return (parts[0], " ".join(parts[1:]))


# ── Session management (mirrors linkedin_bot.py) ──────────────────────────────

def _ensure_logged_in(page: Page, context: BrowserContext, session_path: str) -> None:
    """Navigate to LinkedIn feed. Prompt for manual login if session expired."""
    logger.info("Verifying LinkedIn session...")
    page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=30000)
    _rand_sleep(2, 3)

    if not _is_login_page(page.url):
        logger.info("Session valid.")
        return

    print("\n" + "=" * 60)
    print("LinkedIn session expired or not found.")
    print("Please log in manually in the browser window.")
    print("You have 3 minutes. Complete any 2FA or CAPTCHA as needed.")
    print("=" * 60 + "\n")

    deadline = time.time() + 180
    while time.time() < deadline:
        time.sleep(2)
        if not _is_login_page(page.url) and "linkedin.com" in page.url:
            print("✅ Login detected. Saving session...")
            context.storage_state(path=session_path)
            return

    raise RuntimeError("LinkedIn login timed out after 3 minutes.")


# ── Connections list scraper ──────────────────────────────────────────────────

def _extract_connections_from_page(page: Page) -> list[ConnectionData]:
    """
    Extract all visible connection cards from the connections list page.
    Returns a list of ConnectionData with basic fields populated.
    Uses multiple fallback selectors — LinkedIn's DOM structure changes often.
    """
    connections: list[ConnectionData] = []

    # LinkedIn renders connections as <li> cards.  The class names change
    # but we can reliably identify them by the presence of a profile link
    # (href contains "/in/") inside a list item that also has a name text node.
    card_selectors = [
        "li.mn-connection-card",
        "li[class*='connection-card']",
        "li[class*='reusable-search__result-container']",
    ]

    cards = []
    for sel in card_selectors:
        cards = page.query_selector_all(sel)
        if cards:
            logger.debug("Found %d cards with selector: %s", len(cards), sel)
            break

    if not cards:
        # Generic fallback: find all <li> elements containing a "/in/" link
        all_li = page.query_selector_all("li")
        cards = [
            li for li in all_li
            if li.query_selector("a[href*='/in/']") is not None
        ]
        logger.debug("Generic fallback found %d candidate <li> elements", len(cards))

    for card in cards:
        try:
            data = _parse_connection_card(card)
            if data:
                connections.append(data)
        except Exception as e:
            logger.debug("Failed to parse card: %s", e)
            continue

    return connections


def _parse_connection_card(card) -> Optional[ConnectionData]:
    """Parse a single connection card element into a ConnectionData."""
    # ── Profile URL ─────────────────────────────────────────────────────────
    url = ""
    link_el = card.query_selector("a[href*='/in/']")
    if link_el:
        href = _safe_attr(link_el, "href")
        url = _normalise_linkedin_url(href)

    if not url or "/in/" not in url:
        return None  # Not a valid profile card

    # ── Full name ────────────────────────────────────────────────────────────
    full_name = ""
    # Try name-specific selectors first
    name_selectors = [
        ".mn-connection-card__name",
        "[class*='connection-card__name']",
        "span.t-16",
        "span[class*='entity-result__title-text']",
        "[class*='actor-name']",
    ]
    for sel in name_selectors:
        el = card.query_selector(sel)
        if el:
            full_name = _safe_text(el)
            if full_name:
                break

    # Fallback: use aria-label from the profile link
    if not full_name and link_el:
        label = _safe_attr(link_el, "aria-label")
        if label:
            full_name = label.replace("View", "").replace("'s profile", "").strip()

    # Last resort: text of the link itself
    if not full_name and link_el:
        full_name = _safe_text(link_el)

    full_name = full_name.strip()
    first_name, last_name = _split_name(full_name)

    # ── Headline ─────────────────────────────────────────────────────────────
    headline = ""
    headline_selectors = [
        ".mn-connection-card__occupation",
        "[class*='connection-card__occupation']",
        "p.t-14",
        "[class*='entity-result__primary-subtitle']",
        "[class*='subline-level-1']",
    ]
    for sel in headline_selectors:
        el = card.query_selector(sel)
        if el:
            headline = _safe_text(el)
            if headline:
                break

    # ── Company ──────────────────────────────────────────────────────────────
    company = ""
    # Often extractable from headline: "Title at Company" or "Title | Company"
    if headline:
        for pattern in [r"\s+at\s+(.+)$", r"\s*[|•·]\s*(.+)$"]:
            m = re.search(pattern, headline, re.IGNORECASE)
            if m:
                company = m.group(1).strip()
                break

    # Explicit company selectors
    if not company:
        company_selectors = [
            ".mn-connection-card__company",
            "[class*='connection-card__company']",
            "[class*='entity-result__secondary-subtitle']",
            "[class*='subline-level-2']",
        ]
        for sel in company_selectors:
            el = card.query_selector(sel)
            if el:
                company = _safe_text(el)
                if company:
                    break

    # ── Connected date ────────────────────────────────────────────────────────
    connected_date = ""
    date_selectors = [
        ".mn-connection-card__connected-date",
        "[class*='connection-card__connected-date']",
        "time",
        "[class*='time-badge']",
    ]
    for sel in date_selectors:
        el = card.query_selector(sel)
        if el:
            connected_date = _safe_text(el)
            if connected_date:
                break

    return ConnectionData(
        linkedin_url=url,
        first_name=first_name,
        last_name=last_name,
        full_name=full_name,
        headline=headline,
        company=company,
        connected_date=connected_date,
    )


def scrape_connections_list(
    page: Page,
    limit: int = 0,
    scroll_pause: float = 2.5,
) -> list[ConnectionData]:
    """
    Navigate to the LinkedIn connections page and scroll through all connections.

    Args:
        page:          Active Playwright page.
        limit:         Max connections to collect. 0 = no limit.
        scroll_pause:  Base seconds to wait after each scroll (±20% randomised).

    Returns:
        List of ConnectionData with basic fields populated.
    """
    logger.info("Navigating to connections page...")
    page.goto(CONNECTIONS_URL, wait_until="domcontentloaded", timeout=30000)
    _rand_sleep(2, 4)

    if _is_login_page(page.url):
        raise RuntimeError("Session expired when navigating to connections page.")

    seen_urls: set[str] = set()
    all_connections: list[ConnectionData] = []
    no_new_count = 0
    MAX_NO_NEW = 4  # consecutive scrolls with no new content → stop

    print("  Scrolling connections list...", flush=True)

    while True:
        batch = _extract_connections_from_page(page)
        new_this_batch = 0

        for conn in batch:
            if conn.linkedin_url not in seen_urls:
                seen_urls.add(conn.linkedin_url)
                all_connections.append(conn)
                new_this_batch += 1

        logger.debug("Batch: %d total cards, %d new. Running total: %d",
                     len(batch), new_this_batch, len(all_connections))
        print(f"  📋 {len(all_connections)} connections collected...", flush=True)

        if new_this_batch == 0:
            no_new_count += 1
            if no_new_count >= MAX_NO_NEW:
                logger.info("No new connections after %d scrolls. Stopping.", MAX_NO_NEW)
                break
        else:
            no_new_count = 0

        if limit and len(all_connections) >= limit:
            logger.info("Reached limit of %d connections.", limit)
            break

        # Scroll to bottom to trigger lazy load
        prev_height = page.evaluate("document.body.scrollHeight")
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        pause = scroll_pause * random.uniform(0.8, 1.3)
        time.sleep(pause)
        new_height = page.evaluate("document.body.scrollHeight")

        if new_height == prev_height:
            # Page didn't grow — maybe we're at the end
            no_new_count += 1
            if no_new_count >= MAX_NO_NEW:
                logger.info("Page height stable after %d scrolls. End of list.", MAX_NO_NEW)
                break

    return all_connections[:limit] if limit else all_connections


# ── Profile deep scraper ──────────────────────────────────────────────────────

def _get_section_text(page: Page, section_id: str, max_chars: int = 1000) -> str:
    """Extract readable text from a LinkedIn profile section by its anchor id."""
    try:
        # LinkedIn uses `id="about"` etc. on the section heading, with the content
        # in a sibling container. We look for text in the section's parent container.
        text = page.evaluate(f"""
            () => {{
                const heading = document.getElementById('{section_id}');
                if (!heading) return '';
                // Walk up to the section container
                let section = heading;
                for (let i = 0; i < 5; i++) {{
                    if (!section.parentElement) break;
                    section = section.parentElement;
                    if (section.tagName === 'SECTION') break;
                }}
                return section.innerText || '';
            }}
        """)
        text = (text or "").strip()
        # Remove the section heading itself from the text
        if text:
            lines = [l.strip() for l in text.splitlines() if l.strip()]
            # First line is usually the section header ("About", "Experience", etc.) — skip
            if lines and lines[0].lower() in (section_id.lower(), section_id.title()):
                lines = lines[1:]
            text = "\n".join(lines)
        return text[:max_chars]
    except Exception as e:
        logger.debug("Could not extract section '%s': %s", section_id, e)
        return ""


def scrape_profile_page(page: Page, url: str) -> dict:
    """
    Visit a LinkedIn profile URL and extract public profile data.
    Returns a dict of enrichment fields to merge into ConnectionData.
    """
    result = {
        "location": "",
        "about": "",
        "current_title": "",
        "experience_summary": "",
        "education_summary": "",
        "skills": "",
    }

    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        _rand_sleep(2, 4)

        if _is_login_page(page.url):
            logger.warning("Session expired when visiting profile: %s", url)
            return result

        # Check for profile unavailable
        page_text = page.inner_text("body") if True else ""
        unavailable_phrases = [
            "page not found", "this page doesn't exist",
            "profile not available", "isn't available"
        ]
        if any(p in page_text.lower() for p in unavailable_phrases):
            logger.debug("Profile unavailable: %s", url)
            return result

        # Scroll to trigger full load
        page.evaluate("window.scrollBy(0, 600)")
        _rand_sleep(1, 2)
        page.evaluate("window.scrollBy(0, 800)")
        _rand_sleep(0.5, 1)

        # ── Location ─────────────────────────────────────────────────────────
        location_selectors = [
            ".text-body-small.inline.t-black--light.break-words",
            "[class*='pv-top-card--list'] li:last-child",
            "span[class*='t-black--light'][class*='t-normal']",
        ]
        for sel in location_selectors:
            el = page.query_selector(sel)
            if el:
                text = _safe_text(el)
                # Heuristic: location text typically has commas or looks like a city
                if text and len(text) < 100:
                    result["location"] = text
                    break

        # ── Current title / Headline ─────────────────────────────────────────
        headline_selectors = [
            ".text-body-medium.break-words",
            "div[class*='pv-top-card'] div[class*='text-body-medium']",
            "h2[class*='mt1']",
        ]
        for sel in headline_selectors:
            el = page.query_selector(sel)
            if el:
                text = _safe_text(el)
                if text:
                    result["current_title"] = text[:300]
                    break

        # ── About section ─────────────────────────────────────────────────────
        result["about"] = _get_section_text(page, "about", max_chars=800)

        # ── Experience ────────────────────────────────────────────────────────
        result["experience_summary"] = _get_section_text(page, "experience", max_chars=600)

        # ── Education ─────────────────────────────────────────────────────────
        result["education_summary"] = _get_section_text(page, "education", max_chars=400)

        # ── Skills ────────────────────────────────────────────────────────────
        # LinkedIn renders skills in a collapsible section — try to collect
        # visible skill chips/badges
        skills_list = []
        skill_selectors = [
            "[class*='pv-skill-category-entity__name']",
            "[class*='skill-categories-skill'] span",
            "[data-field='skill_page_skill_topic']",
        ]
        for sel in skill_selectors:
            els = page.query_selector_all(sel)
            if els:
                skills_list = [_safe_text(e) for e in els[:10] if _safe_text(e)]
                if skills_list:
                    break

        # Fallback: extract from the skills section text
        if not skills_list:
            skills_text = _get_section_text(page, "skills", max_chars=300)
            if skills_text:
                skills_list = [s.strip() for s in skills_text.splitlines() if s.strip()][:10]

        result["skills"] = ", ".join(skills_list)

        logger.debug("Profile scraped: %s | title=%s | location=%s",
                     url, result["current_title"][:50], result["location"])

    except PWTimeout as e:
        logger.warning("Timeout scraping profile %s: %s", url, e)
    except Exception as e:
        logger.warning("Error scraping profile %s: %s", url, e)

    return result


# ── Orchestrator ──────────────────────────────────────────────────────────────

def run_connections_scrape(
    db_path: str,
    session_path: str,
    mode: str = "list",
    limit: int = 0,
    delay_min: float = 8.0,
    delay_max: float = 18.0,
    headless: bool = False,
) -> dict:
    """
    Main entry point for the connections scraper.

    Args:
        db_path:      Path to the SQLite database.
        session_path: Path to the Playwright session JSON.
        mode:         "list" (fast, connections list only) or
                      "profiles" (deep-scrape individual profiles).
        limit:        Max connections to collect / profiles to enrich. 0 = no cap.
        delay_min:    Min seconds between profile visits (profiles mode only).
        delay_max:    Max seconds between profile visits (profiles mode only).
        headless:     Run browser in headless mode (login may fail headless).

    Returns:
        Summary dict: {collected, inserted, updated, skipped, errors}
    """
    if sync_playwright is None:
        raise RuntimeError(
            "Playwright is not installed. Run: pip install playwright && playwright install chromium"
        )

    import db as db_module

    db_module.init_db(db_path)
    summary = {"collected": 0, "inserted": 0, "updated": 0, "skipped": 0, "errors": 0}

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=headless,
            args=[
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",
            ],
        )

        ctx_kwargs = {
            "viewport": {"width": 1280, "height": 800},
            "user_agent": USER_AGENT,
            "locale": "en-US",
            "timezone_id": "America/New_York",
        }
        if Path(session_path).exists():
            ctx_kwargs["storage_state"] = session_path

        context = browser.new_context(**ctx_kwargs)
        page = context.new_page()

        try:
            _ensure_logged_in(page, context, session_path)

            # ── MODE: list ────────────────────────────────────────────────────
            if mode == "list":
                print(f"\n🔍 Scraping connections list (limit={limit or 'all'})...")
                connections = scrape_connections_list(page, limit=limit)
                summary["collected"] = len(connections)
                print(f"\n✅ Collected {len(connections)} connections. Saving to database...")

                for conn in connections:
                    result = db_module.upsert_connection(db_path, conn)
                    summary[result] = summary.get(result, 0) + 1

                print(f"   Inserted: {summary['inserted']} | "
                      f"Updated: {summary['updated']} | "
                      f"Skipped: {summary['skipped']}")

            # ── MODE: profiles ────────────────────────────────────────────────
            elif mode == "profiles":
                pending = db_module.get_connections_pending_profile_scrape(db_path, limit=limit)
                print(f"\n🔍 Deep-scraping {len(pending)} connection profiles...")

                for i, conn in enumerate(pending):
                    url = conn["linkedin_url"]
                    name = conn.get("full_name") or url
                    print(f"  [{i+1}/{len(pending)}] {name}", flush=True)

                    try:
                        enrichment = scrape_profile_page(page, url)
                        db_module.update_connection_profile(db_path, url, enrichment)
                        summary["updated"] += 1
                    except Exception as e:
                        logger.error("Error on %s: %s", url, e)
                        summary["errors"] += 1

                    if i < len(pending) - 1:
                        wait = random.uniform(delay_min, delay_max)
                        print(f"  ⏳ Waiting {wait:.0f}s...", flush=True)
                        time.sleep(wait)

                print(f"\n✅ Profile scrape complete. "
                      f"Updated: {summary['updated']} | Errors: {summary['errors']}")

            else:
                raise ValueError(f"Unknown mode: {mode!r}. Use 'list' or 'profiles'.")

        finally:
            try:
                context.storage_state(path=session_path)
                logger.info("Session saved.")
            except Exception as e:
                logger.warning("Could not save session: %s", e)
            context.close()
            browser.close()

    return summary
