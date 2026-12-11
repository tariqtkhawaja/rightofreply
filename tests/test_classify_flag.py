"""Classify+flag stage tests (ticket 09 slice 3) — real Postgres, real gates.

The mechanical claims only mean something against the real database: tier-1
matching determinism, the quote-verification gate refusing fabricated quotes,
idempotence, update-reset re-classification preserving reviewed flags, and the
flag lifecycle columns.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from rightofreply.classification_config import CLASSIFICATION_CONFIG
from rightofreply.classifier import ClassifierError, find_direct_mentions
from rightofreply.classify_pipeline import run_classify_pending
from rightofreply.db import execute_statement, fetch_all

pytestmark = pytest.mark.usefixtures("clean_db")

T = datetime(2026, 12, 1, 9, 0, 0, tzinfo=UTC)

ORG = CLASSIFICATION_CONFIG.org_name  # "Fairfield Civic Trust"


def store_article(
    url: str = "https://example.test/a",
    headline: str = "Council housing plans questioned",
    body_text: str = "The council defended its housing record at a tense meeting.",
) -> int:
    """Insert one article directly at `embedded` — the classify stage's entry
    state. Returns the article id."""
    rows = fetch_all(
        """
        INSERT INTO articles (source_id, url, headline, body_text, status)
        VALUES ('guardian', %s, %s, %s, 'embedded')
        RETURNING id
        """,
        (url, headline, body_text),
    )
    assert rows is not None
    return rows[0]["id"]


def article_row(article_id: int) -> dict:
    rows = fetch_all("SELECT * FROM articles WHERE id = %s", (article_id,))
    assert rows is not None and len(rows) == 1
    return rows[0]


# --- Tier 1: direct mentions -------------------------------------------------


def test_direct_mention_matches_org_name() -> None:
    mention = find_direct_mentions(
        "FCT criticised the council", "A spokesperson spoke.", CLASSIFICATION_CONFIG
    )
    assert mention is not None
    assert "FCT" in mention.matched_terms


def test_direct_mention_matches_alias_case_insensitively() -> None:
    mention = find_direct_mentions(
        "fairfield trust said housing was urgent", "Body.", CLASSIFICATION_CONFIG
    )
    assert mention is not None
    assert mention.matched_terms == ("Fairfield Trust",)


def test_no_direct_mention_when_org_absent() -> None:
    mention = find_direct_mentions(
        "Housing row deepens", "Councillors argued.", CLASSIFICATION_CONFIG
    )
    assert mention is None


# --- Runner: full classification ---------------------------------------------


def test_direct_mention_article_is_flagged() -> None:
    article_id = store_article(
        headline="Council clash: Fairfield Civic Trust demands answers on housing"
    )
    result = run_classify_pending()
    assert (result.articles_classified, result.flags_raised, result.cleared) == (1, 1, 0)
    row = article_row(article_id)
    assert row["status"] == "flagged"
    assert row["classified_concerns"] is True
    flags = fetch_all("SELECT * FROM flags WHERE article_id = %s", (article_id,))
    assert flags is not None and len(flags) == 1
    assert flags[0]["tier"] == "direct-mention"
    assert flags[0]["quote_verified"] is True
    assert flags[0]["review_state"] == "raised"


def test_clear_article_is_classified_not_flagged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    article_id = store_article()
    _fake_cause_verdict(
        monkeypatch, concerns=False, quote="The council defended its housing record"
    )
    result = run_classify_pending()
    assert (result.articles_classified, result.flags_raised, result.cleared) == (1, 0, 1)
    row = article_row(article_id)
    assert row["status"] == "classified"
    assert row["classified_concerns"] is False
    assert fetch_all("SELECT * FROM flags") == []


def test_run_is_idempotent(monkeypatch: pytest.MonkeyPatch) -> None:
    store_article(headline="Fairfield Trust demands answers")
    _fake_cause_verdict(monkeypatch, concerns=False, quote="irrelevant — tier 1 fires first")
    first = run_classify_pending()
    second = run_classify_pending()
    assert first.articles_classified == 1
    assert second.articles_classified == 0
    assert second.flags_raised == 0


# --- Tier 2: the quote-verification gate -------------------------------------


def _fake_cause_verdict(
    monkeypatch: pytest.MonkeyPatch,
    concerns: bool,
    quote: str,
    matched_terms: tuple[str, ...] = ("housing",),
) -> None:
    """Patch the classifier at the HTTP boundary: env config set, endpoint
    stubbed. The real quote-verification gate still runs — only the network is
    faked, so fabricated quotes are genuinely refused."""
    import json as jsonlib

    from rightofreply import classifier as classifier_module

    monkeypatch.setenv("CLASSIFIER_API_BASE", "http://classifier.test/v1")
    monkeypatch.setenv("CLASSIFIER_API_KEY", "test-key")  # noqa: S105 - fixture, not a secret

    def fake_post(url: str, **kwargs: object) -> object:
        class Response:
            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return {
                    "choices": [
                        {
                            "message": {
                                "content": jsonlib.dumps(
                                    {
                                        "concerns": concerns,
                                        "quote": quote,
                                        "matched_terms": list(matched_terms),
                                    }
                                )
                            }
                        }
                    ]
                }

        return Response()

    monkeypatch.setattr(classifier_module.httpx, "post", fake_post)


def test_unverifiable_quote_is_a_loud_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    article_id = store_article()
    # The LLM "quotes" a sentence the article does not contain — the gate must
    # refuse, the transaction rolls back, the article stays `embedded`.
    _fake_cause_verdict(
        monkeypatch, concerns=True, quote="This sentence appears nowhere in the article."
    )
    with pytest.raises(ClassifierError, match="does not appear"):
        run_classify_pending()
    row = article_row(article_id)
    assert row["status"] == "embedded"
    assert row["classified_concerns"] is None  # never half-classified
    assert fetch_all("SELECT * FROM flags") == []


def test_verified_cause_quote_raises_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    article_id = store_article(
        headline="Housing row deepens",
        body_text="Campaigners said the housing waiting list has doubled since spring.",
    )
    _fake_cause_verdict(
        monkeypatch,
        concerns=True,
        quote="the housing waiting list has doubled since spring",
        matched_terms=("housing",),
    )
    result = run_classify_pending()
    assert result.flags_raised == 1
    flags = fetch_all("SELECT * FROM flags WHERE article_id = %s", (article_id,))
    assert flags is not None and len(flags) == 1
    assert flags[0]["tier"] == "cause"
    assert flags[0]["matched_terms"] == ["housing"]
    assert flags[0]["quote_verified"] is True
    assert article_row(article_id)["status"] == "flagged"


# --- Update-reset semantics ---------------------------------------------------


def test_reclassification_replaces_raised_flags_keeps_reviewed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    article_id = store_article(headline="Fairfield Civic Trust demands answers")
    _fake_cause_verdict(monkeypatch, concerns=False, quote="irrelevant")
    assert run_classify_pending().flags_raised == 1

    # A reviewer confirms the flag — history now exists.
    execute_statement(
        "UPDATE flags SET review_state = 'confirmed', reviewed_at = now() WHERE article_id = %s",
        (article_id,),
    )

    # An article update reset it to `embedded` (store semantics); re-run.
    execute_statement(
        "UPDATE articles SET status = 'embedded', classified_concerns = NULL WHERE id = %s",
        (article_id,),
    )
    result = run_classify_pending()
    assert result.articles_classified == 1
    assert result.flags_raised == 0
    assert result.flags_replaced == 0  # confirmed flag is history, not replaced
    flags = fetch_all("SELECT * FROM flags WHERE article_id = %s", (article_id,))
    assert flags is not None and len(flags) == 1
    assert flags[0]["review_state"] == "confirmed"


def test_reclassification_replaces_unresolved_flags(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    article_id = store_article(headline="Fairfield Trust demands answers")
    _fake_cause_verdict(monkeypatch, concerns=False, quote="irrelevant")
    assert run_classify_pending().flags_raised == 1

    # Config changed or verdict changed: re-run after an update reset.
    execute_statement(
        "UPDATE articles SET status = 'embedded', classified_concerns = NULL WHERE id = %s",
        (article_id,),
    )
    result = run_classify_pending()
    assert result.flags_replaced == 1
    flags = fetch_all("SELECT * FROM flags WHERE article_id = %s", (article_id,))
    assert flags is not None and len(flags) == 1  # one fresh raised flag
    assert flags[0]["review_state"] == "raised"


# --- Status filters on the spine ----------------------------------------------


def test_non_embedded_articles_are_untouched(monkeypatch: pytest.MonkeyPatch) -> None:
    store_article(url="https://example.test/embedded")
    rows = fetch_all(
        """
        INSERT INTO articles (source_id, url, headline, body_text, status)
        VALUES ('guardian', 'https://example.test/stored', 'h', 'b', 'stored')
        RETURNING id
        """
    )
    assert rows is not None
    _fake_cause_verdict(
        monkeypatch, concerns=False, quote="The council defended its housing record"
    )
    result = run_classify_pending()
    assert result.articles_classified == 1  # only the embedded one
