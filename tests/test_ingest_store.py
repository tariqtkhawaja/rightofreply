"""Store + ingest stage tests (ticket 09 slice) — real Postgres, real idempotence.

The failure semantics decided in ticket 09 are mechanical claims; they only
mean something against the real database: success-only cursor advance, newer
timestamp updates + status reset, unchanged timestamp no-op, re-run safety.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from rightofreply.db import fetch_all
from rightofreply.ingest import get_cursor, run_ingest
from rightofreply.sources.base import ArticleRecord, SourceFetchError
from rightofreply.store import store_articles

pytestmark = pytest.mark.usefixtures("clean_db")

T = datetime(2026, 12, 1, 9, 0, 0, tzinfo=UTC)


def make_record(url: str = "https://example.test/a", updated: datetime | None = T) -> ArticleRecord:
    return ArticleRecord(
        source_id="guardian",
        url=url,
        published_at=T,
        updated_at=updated,
        attribution="Test Byline",
        headline="Test headline",
        body_text="Test body text.",
    )


class FakeClient:
    """Fake SourceClient returning canned records; optional failure."""

    def __init__(self, records: list[ArticleRecord], fail: bool = False) -> None:
        self.records = records
        self.fail = fail
        self.calls: list[str | None] = []

    def fetch_since(self, cursor: str | None) -> list[ArticleRecord]:
        self.calls.append(cursor)
        if self.fail:
            raise SourceFetchError("boom")
        return self.records


@pytest.fixture
def fake_guardian(monkeypatch: pytest.MonkeyPatch):
    """Swap the guardian source's client for a FakeClient; returns it."""
    from rightofreply import ingest as ingest_mod
    from rightofreply.sources import guardian as guardian_mod

    holder: FakeClient = FakeClient([])

    class _ClientWrapper:
        def fetch_since(self, cursor: str | None) -> list[ArticleRecord]:
            return holder.fetch_since(cursor)

    monkeypatch.setattr(guardian_mod.GuardianClient, "fetch_since", _ClientWrapper.fetch_since)
    # also the instance on the registered source
    monkeypatch.setattr(ingest_mod.SOURCES["guardian"], "client", guardian_mod.GuardianClient())
    holder._instance = ingest_mod.SOURCES["guardian"].client  # type: ignore[attr-defined]
    return holder


def test_store_inserts_new_url() -> None:
    outcome = store_articles([make_record()])
    assert (outcome.inserted, outcome.updated, outcome.unchanged) == (1, 0, 0)
    rows = fetch_all("SELECT * FROM articles")
    assert len(rows) == 1
    assert rows[0]["status"] == "stored"
    assert rows[0]["classified_concerns"] is None  # distinct from false


def test_store_same_url_unchanged_is_noop() -> None:
    store_articles([make_record()])
    outcome = store_articles([make_record()])
    assert (outcome.inserted, outcome.updated, outcome.unchanged) == (0, 0, 1)
    assert len(fetch_all("SELECT * FROM articles")) == 1


def test_store_newer_timestamp_updates_and_resets_status() -> None:
    store_articles([make_record()])
    fetch_all("UPDATE articles SET status = 'classified', classified_concerns = true")
    later = datetime(2026, 12, 2, 9, 0, 0, tzinfo=UTC)
    outcome = store_articles([make_record(updated=later)])
    assert (outcome.inserted, outcome.updated, outcome.unchanged) == (0, 1, 0)
    row = fetch_all("SELECT * FROM articles")[0]
    assert row["status"] == "stored"  # reset — downstream stages re-run
    assert row["classified_concerns"] is None
    assert row["updated_at"] == later


def test_store_older_timestamp_is_noop() -> None:
    later = datetime(2026, 12, 2, 9, 0, 0, tzinfo=UTC)
    store_articles([make_record(updated=later)])
    outcome = store_articles([make_record()])  # older update
    assert outcome.unchanged == 1


def test_ingest_advances_cursor_on_success(fake_guardian) -> None:
    fake_guardian.records = [make_record()]
    result = run_ingest("guardian")
    assert result.success is True
    assert result.outcome is not None and result.outcome.inserted == 1
    assert get_cursor("guardian") == "2026-12-01"


def test_ingest_failed_pull_leaves_cursor_and_stores_nothing(fake_guardian) -> None:
    fake_guardian.fail = True
    result = run_ingest("guardian")
    assert result.success is False
    assert result.outcome is None
    assert get_cursor("guardian") is None  # unknown coverage stays unknown
    assert fetch_all("SELECT * FROM articles") == []


def test_ingest_rerun_is_safe(fake_guardian) -> None:
    fake_guardian.records = [make_record()]
    run_ingest("guardian")
    fake_guardian.records = [make_record()]  # same article pulled again
    result = run_ingest("guardian")
    assert result.outcome is not None and result.outcome.unchanged == 1
    assert len(fetch_all("SELECT * FROM articles")) == 1


def test_ingest_unknown_source_raises(fake_guardian) -> None:
    with pytest.raises(KeyError):
        run_ingest("does-not-exist")
