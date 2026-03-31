"""
tests/test_connections.py — Tests for the connections scraper feature.

Covers:
  - db.py: connections table schema, upsert, update_profile, search, counts
  - connections_scraper.py: helper functions (URL normalisation, name splitting,
    card parsing logic via mocks)

Run with:
    python3 -m pytest tests/test_connections.py -v
"""

import sys
import os
import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch, PropertyMock

# Make sure the project root is on the path
sys.path.insert(0, str(Path(__file__).parent.parent))

import db
from connections_scraper import (
    ConnectionData,
    _normalise_linkedin_url,
    _split_name,
    _parse_connection_card,
    _safe_text,
    _safe_attr,
    _is_login_page,
)


# ── Fixtures ──────────────────────────────────────────────────────────────────

def make_temp_db() -> str:
    """Create a fresh temporary database and return its path."""
    f = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    f.close()
    db.init_db(f.name)
    return f.name


def sample_connection(**overrides) -> ConnectionData:
    defaults = dict(
        linkedin_url="https://www.linkedin.com/in/janedoe",
        first_name="Jane",
        last_name="Doe",
        full_name="Jane Doe",
        headline="Product Manager at Acme Corp",
        company="Acme Corp",
        location="Toronto, ON",
        about="I build products.",
        connected_date="Connected 2 months ago",
    )
    defaults.update(overrides)
    return ConnectionData(**defaults)


# ── db.py: Schema ─────────────────────────────────────────────────────────────

class TestSchema:
    def test_init_creates_connections_table(self):
        db_path = make_temp_db()
        conn = sqlite3.connect(db_path)
        tables = {row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()}
        conn.close()
        os.unlink(db_path)
        assert "connections" in tables

    def test_init_creates_contacts_and_daily_log_tables(self):
        db_path = make_temp_db()
        conn = sqlite3.connect(db_path)
        tables = {row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()}
        conn.close()
        os.unlink(db_path)
        assert "contacts" in tables
        assert "daily_log" in tables

    def test_init_is_idempotent(self):
        """Calling init_db twice should not raise errors."""
        db_path = make_temp_db()
        db.init_db(db_path)  # second call
        os.unlink(db_path)


# ── db.py: upsert_connection ──────────────────────────────────────────────────

class TestUpsertConnection:
    def test_insert_new_connection(self):
        db_path = make_temp_db()
        conn = sample_connection()
        result = db.upsert_connection(db_path, conn)
        os.unlink(db_path)
        assert result == "inserted"

    def test_upsert_returns_updated_on_second_call(self):
        db_path = make_temp_db()
        conn = sample_connection()
        db.upsert_connection(db_path, conn)
        result = db.upsert_connection(db_path, conn)
        os.unlink(db_path)
        assert result == "updated"

    def test_data_persisted_correctly(self):
        db_path = make_temp_db()
        conn = sample_connection()
        db.upsert_connection(db_path, conn)
        rows = db.get_all_connections(db_path)
        os.unlink(db_path)
        assert len(rows) == 1
        row = rows[0]
        assert row["linkedin_url"] == "https://www.linkedin.com/in/janedoe"
        assert row["first_name"] == "Jane"
        assert row["last_name"] == "Doe"
        assert row["full_name"] == "Jane Doe"
        assert row["headline"] == "Product Manager at Acme Corp"
        assert row["company"] == "Acme Corp"

    def test_multiple_connections_inserted(self):
        db_path = make_temp_db()
        for i in range(5):
            conn = sample_connection(
                linkedin_url=f"https://www.linkedin.com/in/user{i}",
                full_name=f"User {i}",
            )
            db.upsert_connection(db_path, conn)
        rows = db.get_all_connections(db_path)
        os.unlink(db_path)
        assert len(rows) == 5

    def test_upsert_with_dict(self):
        """upsert_connection should also accept a plain dict."""
        db_path = make_temp_db()
        data = {
            "linkedin_url": "https://www.linkedin.com/in/dictuser",
            "first_name": "Dict",
            "last_name": "User",
            "full_name": "Dict User",
            "headline": "Engineer",
            "company": "Widgets Inc",
            "connected_date": "",
        }
        result = db.upsert_connection(db_path, data)
        rows = db.get_all_connections(db_path)
        os.unlink(db_path)
        assert result == "inserted"
        assert rows[0]["full_name"] == "Dict User"

    def test_upsert_skips_empty_url(self):
        db_path = make_temp_db()
        conn = sample_connection(linkedin_url="")
        result = db.upsert_connection(db_path, conn)
        rows = db.get_all_connections(db_path)
        os.unlink(db_path)
        assert result == "skipped"
        assert len(rows) == 0

    def test_profile_scraped_defaults_to_zero(self):
        db_path = make_temp_db()
        db.upsert_connection(db_path, sample_connection())
        rows = db.get_all_connections(db_path)
        os.unlink(db_path)
        assert rows[0]["profile_scraped"] == 0


# ── db.py: update_connection_profile ─────────────────────────────────────────

class TestUpdateConnectionProfile:
    def test_updates_enrichment_fields(self):
        db_path = make_temp_db()
        db.upsert_connection(db_path, sample_connection())
        enrichment = {
            "location": "San Francisco, CA",
            "about": "I love building things.",
            "current_title": "Senior PM at Acme",
            "experience_summary": "Acme Corp — 3 years\nStartup — 2 years",
            "education_summary": "MIT — CS",
            "skills": "Python, SQL, Product Strategy",
        }
        db.update_connection_profile(
            db_path, "https://www.linkedin.com/in/janedoe", enrichment
        )
        rows = db.get_all_connections(db_path)
        os.unlink(db_path)
        row = rows[0]
        assert row["location"] == "San Francisco, CA"
        assert row["about"] == "I love building things."
        assert row["current_title"] == "Senior PM at Acme"
        assert row["skills"] == "Python, SQL, Product Strategy"
        assert row["profile_scraped"] == 1

    def test_profile_scraped_at_is_set(self):
        db_path = make_temp_db()
        db.upsert_connection(db_path, sample_connection())
        db.update_connection_profile(
            db_path, "https://www.linkedin.com/in/janedoe", {"location": "NYC"}
        )
        rows = db.get_all_connections(db_path)
        os.unlink(db_path)
        assert rows[0]["profile_scraped_at"] is not None

    def test_does_not_overwrite_with_empty(self):
        """Empty strings in enrichment should not overwrite existing data."""
        db_path = make_temp_db()
        db.upsert_connection(db_path, sample_connection())
        # First update
        db.update_connection_profile(
            db_path,
            "https://www.linkedin.com/in/janedoe",
            {"location": "Toronto, ON", "skills": "Python"},
        )
        # Second update with empty location
        db.update_connection_profile(
            db_path,
            "https://www.linkedin.com/in/janedoe",
            {"location": "", "skills": "SQL"},
        )
        rows = db.get_all_connections(db_path)
        os.unlink(db_path)
        # Location should be preserved, skills updated
        assert rows[0]["location"] == "Toronto, ON"
        assert rows[0]["skills"] == "SQL"


# ── db.py: get_connections_pending_profile_scrape ─────────────────────────────

class TestPendingProfileScrape:
    def test_returns_only_unscraped(self):
        db_path = make_temp_db()
        # Insert 3 connections
        for i in range(3):
            db.upsert_connection(db_path, sample_connection(
                linkedin_url=f"https://www.linkedin.com/in/user{i}",
                full_name=f"User {i}",
            ))
        # Mark one as scraped
        db.update_connection_profile(
            db_path, "https://www.linkedin.com/in/user0", {"location": "NYC"}
        )
        pending = db.get_connections_pending_profile_scrape(db_path)
        os.unlink(db_path)
        assert len(pending) == 2
        urls = {p["linkedin_url"] for p in pending}
        assert "https://www.linkedin.com/in/user0" not in urls

    def test_respects_limit(self):
        db_path = make_temp_db()
        for i in range(10):
            db.upsert_connection(db_path, sample_connection(
                linkedin_url=f"https://www.linkedin.com/in/user{i}",
                full_name=f"User {i}",
            ))
        pending = db.get_connections_pending_profile_scrape(db_path, limit=3)
        os.unlink(db_path)
        assert len(pending) == 3


# ── db.py: get_connections_count ─────────────────────────────────────────────

class TestConnectionsCount:
    def test_count_empty_db(self):
        db_path = make_temp_db()
        counts = db.get_connections_count(db_path)
        os.unlink(db_path)
        assert counts == {"total": 0, "deep_scraped": 0, "list_only": 0}

    def test_count_mixed(self):
        db_path = make_temp_db()
        for i in range(4):
            db.upsert_connection(db_path, sample_connection(
                linkedin_url=f"https://www.linkedin.com/in/user{i}",
                full_name=f"User {i}",
            ))
        # Deep scrape 2 of them
        for i in range(2):
            db.update_connection_profile(
                db_path, f"https://www.linkedin.com/in/user{i}", {"location": "NYC"}
            )
        counts = db.get_connections_count(db_path)
        os.unlink(db_path)
        assert counts["total"] == 4
        assert counts["deep_scraped"] == 2
        assert counts["list_only"] == 2


# ── db.py: search_connections ────────────────────────────────────────────────

class TestSearchConnections:
    def _setup_db(self) -> str:
        db_path = make_temp_db()
        connections = [
            sample_connection(
                linkedin_url="https://www.linkedin.com/in/alicemachinelearning",
                full_name="Alice Smith",
                headline="ML Engineer at Google",
                company="Google",
                skills="Python, TensorFlow, Machine Learning",
            ),
            sample_connection(
                linkedin_url="https://www.linkedin.com/in/bobdesign",
                full_name="Bob Jones",
                headline="UX Designer at Figma",
                company="Figma",
                skills="Figma, Sketch, User Research",
            ),
            sample_connection(
                linkedin_url="https://www.linkedin.com/in/carolproduct",
                full_name="Carol Brown",
                headline="Product Manager at Stripe",
                company="Stripe",
                skills="Roadmapping, SQL, Analytics",
            ),
        ]
        for conn in connections:
            db.upsert_connection(db_path, conn)
        return db_path

    def test_search_by_name(self):
        db_path = self._setup_db()
        results = db.search_connections(db_path, "Alice")
        os.unlink(db_path)
        assert len(results) == 1
        assert results[0]["full_name"] == "Alice Smith"

    def test_search_by_company(self):
        db_path = self._setup_db()
        results = db.search_connections(db_path, "Stripe")
        os.unlink(db_path)
        assert len(results) == 1
        assert results[0]["company"] == "Stripe"

    def test_search_by_skill(self):
        db_path = self._setup_db()
        results = db.search_connections(db_path, "TensorFlow")
        os.unlink(db_path)
        assert len(results) == 1
        assert results[0]["full_name"] == "Alice Smith"

    def test_search_no_results(self):
        db_path = self._setup_db()
        results = db.search_connections(db_path, "quantum_xyzzy_notexist")
        os.unlink(db_path)
        assert len(results) == 0

    def test_search_case_insensitive(self):
        db_path = self._setup_db()
        results = db.search_connections(db_path, "machine learning")
        os.unlink(db_path)
        assert len(results) >= 1

    def test_search_respects_limit(self):
        db_path = self._setup_db()
        results = db.search_connections(db_path, "e", limit=1)  # all names have 'e'
        os.unlink(db_path)
        assert len(results) <= 1


# ── connections_scraper.py: helper functions ──────────────────────────────────

class TestNormaliseLinkedInUrl:
    def test_strips_query_params(self):
        url = "https://www.linkedin.com/in/janedoe?miniProfileUrn=abc123"
        assert _normalise_linkedin_url(url) == "https://www.linkedin.com/in/janedoe"

    def test_strips_trailing_slash(self):
        url = "https://www.linkedin.com/in/janedoe/"
        assert _normalise_linkedin_url(url) == "https://www.linkedin.com/in/janedoe"

    def test_strips_both(self):
        url = "https://www.linkedin.com/in/janedoe/?trk=something&param=2"
        assert _normalise_linkedin_url(url) == "https://www.linkedin.com/in/janedoe"

    def test_handles_empty_string(self):
        assert _normalise_linkedin_url("") == ""

    def test_handles_url_without_params(self):
        url = "https://www.linkedin.com/in/johndoe"
        assert _normalise_linkedin_url(url) == url


class TestSplitName:
    def test_two_part_name(self):
        assert _split_name("Jane Doe") == ("Jane", "Doe")

    def test_single_name(self):
        assert _split_name("Jane") == ("Jane", "")

    def test_multi_part_last_name(self):
        first, last = _split_name("María de la Cruz")
        assert first == "María"
        assert last == "de la Cruz"

    def test_empty_string(self):
        assert _split_name("") == ("", "")

    def test_strips_whitespace(self):
        first, last = _split_name("  Jane   Doe  ")
        assert first == "Jane"
        assert last == "Doe"


class TestIsLoginPage:
    def test_detects_login_url(self):
        assert _is_login_page("https://www.linkedin.com/login") is True

    def test_detects_checkpoint_url(self):
        assert _is_login_page("https://www.linkedin.com/checkpoint/challenge/") is True

    def test_feed_is_not_login(self):
        assert _is_login_page("https://www.linkedin.com/feed/") is False

    def test_profile_is_not_login(self):
        assert _is_login_page("https://www.linkedin.com/in/janedoe") is False


class TestSafeText:
    def test_returns_inner_text(self):
        mock_el = MagicMock()
        mock_el.inner_text.return_value = "  Hello World  "
        assert _safe_text(mock_el) == "Hello World"

    def test_returns_default_on_exception(self):
        mock_el = MagicMock()
        mock_el.inner_text.side_effect = Exception("DOM error")
        assert _safe_text(mock_el, default="fallback") == "fallback"

    def test_returns_default_on_none(self):
        mock_el = MagicMock()
        mock_el.inner_text.return_value = None
        assert _safe_text(mock_el) == ""


class TestSafeAttr:
    def test_returns_attribute(self):
        mock_el = MagicMock()
        mock_el.get_attribute.return_value = "  https://example.com  "
        assert _safe_attr(mock_el, "href") == "https://example.com"

    def test_returns_default_on_none(self):
        mock_el = MagicMock()
        mock_el.get_attribute.return_value = None
        assert _safe_attr(mock_el, "href") == ""

    def test_returns_default_on_exception(self):
        mock_el = MagicMock()
        mock_el.get_attribute.side_effect = Exception("DOM gone")
        assert _safe_attr(mock_el, "href", default="N/A") == "N/A"


# ── connections_scraper.py: _parse_connection_card (mock DOM) ─────────────────

class TestParseConnectionCard:
    def _make_card(
        self,
        href: str = "https://www.linkedin.com/in/janedoe",
        name_text: str = "Jane Doe",
        headline_text: str = "Product Manager at Acme",
        aria_label: str = "",
    ):
        """Build a minimal mock card element."""
        link_el = MagicMock()
        link_el.get_attribute.side_effect = lambda attr: (
            href if attr == "href" else (aria_label or "")
        )
        link_el.inner_text.return_value = name_text

        name_el = MagicMock()
        name_el.inner_text.return_value = name_text

        headline_el = MagicMock()
        headline_el.inner_text.return_value = headline_text

        card = MagicMock()

        def query_selector(sel):
            if "href*='/in/'" in sel or "a[href" in sel:
                return link_el
            if "name" in sel.lower() and ("mn-connection" in sel or "entity" in sel or "t-16" in sel):
                return name_el
            if "occupation" in sel.lower() or "t-14" in sel or "subtitle" in sel:
                return headline_el
            return None

        card.query_selector.side_effect = query_selector
        return card

    def test_parses_valid_card(self):
        card = self._make_card()
        result = _parse_connection_card(card)
        assert result is not None
        assert "/in/janedoe" in result.linkedin_url
        assert result.full_name == "Jane Doe"
        assert result.first_name == "Jane"
        assert result.last_name == "Doe"

    def test_returns_none_if_no_profile_link(self):
        card = MagicMock()
        card.query_selector.return_value = None
        result = _parse_connection_card(card)
        assert result is None

    def test_returns_none_if_url_has_no_in_path(self):
        card = self._make_card(href="https://www.linkedin.com/company/acme")
        # query_selector for 'a[href*="/in/"]' won't match
        card.query_selector.return_value = None
        result = _parse_connection_card(card)
        assert result is None

    def test_company_extracted_from_headline_at_pattern(self):
        card = self._make_card(headline_text="Product Manager at Acme Corp")
        result = _parse_connection_card(card)
        assert result is not None
        assert result.company == "Acme Corp"

    def test_company_extracted_from_headline_pipe_pattern(self):
        card = self._make_card(headline_text="Product Manager | Acme Corp")
        result = _parse_connection_card(card)
        assert result is not None
        assert result.company == "Acme Corp"

    def test_url_is_normalised(self):
        card = self._make_card(
            href="https://www.linkedin.com/in/janedoe?miniProfileUrn=abc"
        )
        result = _parse_connection_card(card)
        assert result is not None
        assert "?" not in result.linkedin_url


# ── Integration: existing db functions still work ─────────────────────────────

class TestExistingDbFunctionsUnchanged:
    """Sanity-check that the connections schema addition didn't break existing API."""

    def test_insert_and_get_contact(self):
        db_path = make_temp_db()
        result = db.insert_contact(
            db_path, "Alice", "Smith", "Acme", "https://linkedin.com/in/alice"
        )
        assert result == "inserted"
        pending = db.get_pending_contacts(db_path, 10)
        os.unlink(db_path)
        assert len(pending) == 1
        assert pending[0]["first_name"] == "Alice"

    def test_update_contact_status(self):
        db_path = make_temp_db()
        db.insert_contact(
            db_path, "Bob", "Jones", "Widgetco", "https://linkedin.com/in/bob"
        )
        pending = db.get_pending_contacts(db_path, 10)
        db.update_contact_status(db_path, pending[0]["id"], "contacted")
        counts = db.get_status_counts(db_path)
        os.unlink(db_path)
        assert counts["contacted"] == 1
        assert counts["pending"] == 0

    def test_get_status_counts(self):
        db_path = make_temp_db()
        counts = db.get_status_counts(db_path)
        os.unlink(db_path)
        assert "pending" in counts
        assert "contacted" in counts
        assert "total" in counts


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-v"]))
