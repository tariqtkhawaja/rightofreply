"""Draft stage tests (ticket 17) — real Postgres+pgvector, the citation gate
genuinely runs (only the network is faked), refusal states exercised.

Covers: retrieval with similarity floors, verified citations stored as
structured data, the human review lifecycle (raised → confirmed → drafted →
approved), zero-citation rejection, unknown-chunk citations marked unverified,
idempotent re-runs, and the mechanical gates: a draft with every citation
failed is refused outright; the drafter is never invoked on empty retrieval.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

import pytest

from rightofreply.db import fetch_all
from rightofreply.draft_pipeline import run_draft_pending
from rightofreply.sources.base import ArticleRecord
from rightofreply.store import store_articles

pytestmark = pytest.mark.usefixtures("clean_db")

T = datetime(2026, 12, 1, 9, 0, 0, tzinfo=UTC)

ORG_DOC = (
    "[SYNTHETIC CORPUS — internal] Fairfield Civic Trust policy: housing.\n\n"
    "Position on housing: Partnership over grandstanding — we work with, "
    "not around, communities."
)

NEWS_BODY = (
    "Housing plans in Fairfield have prompted questions.\n\n"
    "The council says the Fairfield Civic Trust was consulted, but residents "
    "disagree and the trust has asked for the papers to be published."
)


class DeterministicEmbedder:
    """Shared deterministic embedder — corpus vectors (embed stage) and query
    vectors (draft stage retrieval) come from the same model, as they must."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            if "housing" in text.casefold():
                vectors.append([1.0] + [0.0] * 1535)
            else:
                vectors.append([0.0, 1.0] + [0.0] * 1534)
        return vectors


def seed_world() -> int:
    """One flagged article + org-policy chunk + embeddings, via the real
    embedder seam (faked to deterministic vectors). Returns the flag id."""
    store_articles(
        [
            ArticleRecord(
                source_id="guardian",
                url="https://example.test/mention",
                published_at=T,
                updated_at=T,
                attribution="Test Byline",
                headline="Fairfield Civic Trust demands answers over housing record",
                body_text=NEWS_BODY,
            )
        ]
    )

    _embed_all(DeterministicEmbedder())

    # The real classify stage raises the flag — Tier 1 is deterministic, so
    # this direct-mention article flags without any classifier key.
    from rightofreply.classify_pipeline import run_classify_pending

    run_classify_pending()

    # Org corpus: a policy document chunk (the org's own position).
    with _connect() as conn:
        row = conn.execute(
            """
            INSERT INTO chunks (corpus, document_key, seq, headline, text)
            VALUES ('org', 'policy-housing', 0, 'Housing policy', %s)
            RETURNING id
            """,
            (ORG_DOC,),
        ).fetchone()
        assert row is not None
        org_chunk_id = row["id"]
        vector = DeterministicEmbedder().embed([ORG_DOC])[0]
        conn.execute(
            """
            INSERT INTO embeddings (chunk_id, embedding, model, dimensions)
            VALUES (%s, %s, 'test-model', 1536)
            """,
            (org_chunk_id, vector),
        )
        flag_row = conn.execute("SELECT id FROM flags ORDER BY id").fetchone()
        assert flag_row is not None
        return int(flag_row["id"])


def _embed_all(embedder: Any) -> None:
    """Run the real embed stage with the given embedder."""
    from rightofreply.embed_pipeline import run_embed_pending

    run_embed_pending(embedder)


def _connect():
    from rightofreply.db import connect

    return connect()


def _fake_drafter(monkeypatch: pytest.MonkeyPatch, citations: list[dict[str, Any]]) -> None:
    """Patch the drafter at the HTTP boundary: env config set, endpoint
    stubbed. The real citation-verification gate still runs — fabricated
    quotes are genuinely refused."""

    def fake_post(url: str, **kwargs: object) -> object:
        class Response:
            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return {
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {"text": "Draft text.", "citations": citations}
                                )
                            }
                        }
                    ]
                }

        return Response()

    from rightofreply import drafter as drafter_module

    monkeypatch.setenv("DRAFTER_API_BASE", "http://drafter.test/v1")
    monkeypatch.setenv("DRAFTER_API_KEY", "test-key")  # noqa: S105 - fixture, not a secret
    monkeypatch.setattr(drafter_module.httpx, "post", fake_post)


def _confirm_flag(flag_id: int) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE flags SET review_state = 'confirmed', reviewed_at = now() WHERE id = %s",
            (flag_id,),
        )


def test_draft_happy_path_cites_verified_chunks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    flag_id = seed_world()
    _confirm_flag(flag_id)

    chunk_rows = fetch_all("SELECT id, seq FROM chunks WHERE corpus = 'news' ORDER BY seq")
    news_body_chunk_id = next(r["id"] for r in chunk_rows if r["seq"] == 1)
    org_rows = fetch_all("SELECT id FROM chunks WHERE corpus = 'org' ORDER BY seq")
    org_chunk_id = org_rows[0]["id"]

    # The drafter cites real chunk text (verbatim) — the gate must pass.
    _fake_drafter(
        monkeypatch,
        [
            {"chunk_id": news_body_chunk_id, "cited_text": "Housing plans in Fairfield"},
            {"chunk_id": org_chunk_id, "cited_text": "Partnership over grandstanding"},
        ],
    )
    result = run_draft_pending(embedder=DeterministicEmbedder())
    assert result.flags_drafted == 1
    assert result.drafts_created == 1
    assert result.citations_verified == 2

    draft = fetch_all("SELECT * FROM drafts ORDER BY id DESC LIMIT 1")[0]
    assert draft["flag_id"] == flag_id
    assert draft["version"] == 1
    assert draft["refusal_state"] == "none"
    assert draft["approved_at"] is None

    citations = fetch_all(
        "SELECT * FROM draft_citations WHERE draft_id = %s ORDER BY seq", (draft["id"],)
    )
    assert len(citations) == 2
    assert all(c["quote_verified"] for c in citations)
    assert {c["corpus"] for c in citations} == {"news", "org"}

    flag = fetch_all("SELECT review_state FROM flags WHERE id = %s", (flag_id,))[0]
    assert flag["review_state"] == "drafted"


def test_fabricated_citation_is_marked_unverified_and_all_failed_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    flag_id = seed_world()
    _confirm_flag(flag_id)
    chunk_rows = fetch_all("SELECT id, seq FROM chunks WHERE corpus = 'news' ORDER BY seq")
    news_body_chunk_id = next(r["id"] for r in chunk_rows if r["seq"] == 1)

    # One fabricated quote (not in the chunk), one real — the real one passes,
    # the fabricated is stored UNVERIFIED (review sees the gate's verdict).
    _fake_drafter(
        monkeypatch,
        [
            {"chunk_id": news_body_chunk_id, "cited_text": "Totally invented words"},
            {
                "chunk_id": news_body_chunk_id,
                "cited_text": "The council says the Fairfield Civic Trust was consulted",
            },
        ],
    )
    result = run_draft_pending(embedder=DeterministicEmbedder())
    assert result.drafts_created == 1
    assert result.citations_verified == 1
    rows = fetch_all(
        """
        SELECT cited_text, quote_verified FROM draft_citations
         WHERE draft_id = (SELECT max(id) FROM drafts)
        """
    )
    assert len(rows) == 2
    assert sorted(c["quote_verified"] for c in rows) == [False, True]

    # Now the all-failed case on a second flag round: a draft whose every
    # citation fails verification is refused outright — nothing is stored for
    # it, the flag keeps a refusal row, and drafting continues (a fabricated
    # citation is a per-flag mechanical outcome, not a run-aborting failure).
    with _connect() as conn:
        conn.execute("UPDATE flags SET review_state = 'confirmed' WHERE id = %s", (flag_id,))
        conn.execute("DELETE FROM drafts WHERE flag_id = %s", (flag_id,))
    _fake_drafter(
        monkeypatch,
        [
            {"chunk_id": news_body_chunk_id, "cited_text": "Invented one"},
            {"chunk_id": news_body_chunk_id, "cited_text": "Invented two"},
        ],
    )
    result = run_draft_pending(embedder=DeterministicEmbedder())
    assert result.drafts_created == 0
    assert result.refusals == 1
    # Nothing stored for the refused flag; it stays `confirmed` (the next run
    # retries it) — the refusal is loud in logs.
    assert fetch_all("SELECT count(*) AS n FROM drafts")[0]["n"] == 0
    flag = fetch_all("SELECT review_state FROM flags WHERE id = %s", (flag_id,))[0]
    assert flag["review_state"] == "confirmed"


def test_unknown_chunk_citation_is_stored_unverified(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A fabricated citation (naming a chunk that doesn't exist) is evidence:
    stored UNVERIFIED for review, never silently dropped."""
    flag_id = seed_world()
    _confirm_flag(flag_id)
    chunk_rows = fetch_all("SELECT id, seq FROM chunks WHERE corpus = 'news' ORDER BY seq")
    body_chunk_id = next(r["id"] for r in chunk_rows if r["seq"] == 1)
    _fake_drafter(
        monkeypatch,
        [
            {"chunk_id": 999_999, "cited_text": "Cited from a chunk that isn't there"},
            {
                "chunk_id": body_chunk_id,
                "cited_text": "The council says the Fairfield Civic Trust was consulted",
            },
        ],
    )
    result = run_draft_pending(embedder=DeterministicEmbedder())
    # The real citation passes the gate, so the draft stores — with the
    # fabricated one alongside it, marked UNVERIFIED.
    assert result.drafts_created == 1
    assert result.citations_verified == 1
    rows = fetch_all(
        """
        SELECT chunk_id, corpus, cited_text, quote_verified FROM draft_citations
         WHERE draft_id = (SELECT max(id) FROM drafts) ORDER BY seq
        """
    )
    assert len(rows) == 2
    fabricated, verified = rows
    assert fabricated["chunk_id"] is None
    assert fabricated["corpus"] == "unknown"
    assert fabricated["quote_verified"] is False
    assert verified["quote_verified"] is True


def test_run_continues_after_gate_refusal(monkeypatch: pytest.MonkeyPatch) -> None:
    """A flag whose every citation fails verification does not abort the run:
    the remaining flags still get drafted (the batch-abort was the defect)."""
    flag_id = seed_world()
    _confirm_flag(flag_id)
    # A second flagged article: ingest + confirm another direct-mention flag.
    store_articles(
        [
            ArticleRecord(
                source_id="guardian",
                url="https://example.test/mention-2",
                published_at=T,
                updated_at=T,
                attribution="Test Byline",
                headline="Fairfield Civic Trust faces fresh housing questions",
                body_text=NEWS_BODY,
            )
        ]
    )
    _embed_all(DeterministicEmbedder())
    from rightofreply.classify_pipeline import run_classify_pending

    run_classify_pending()
    with _connect() as conn:
        conn.execute(
            "UPDATE flags SET review_state = 'confirmed', reviewed_at = now()"
            " WHERE review_state = 'raised'"
        )
    flags = fetch_all("SELECT id FROM flags WHERE review_state = 'confirmed' ORDER BY id")
    assert len(flags) == 2
    first_flag_id, second_flag_id = int(flags[0]["id"]), int(flags[1]["id"])

    chunk_rows = fetch_all("SELECT id, seq FROM chunks WHERE corpus = 'news' ORDER BY seq")
    body_chunk_id = next(r["id"] for r in chunk_rows if r["seq"] == 1)
    real_quote = "The council says the Fairfield Civic Trust was consulted"

    # First flag cites only fabrications (gate refusal); second cites real
    # text. The run must refuse the first AND draft the second.
    calls: list[list[dict[str, Any]]] = [
        [
            {"chunk_id": body_chunk_id, "cited_text": "Invented A"},
            {"chunk_id": body_chunk_id, "cited_text": "Invented B"},
        ],
        [{"chunk_id": body_chunk_id, "cited_text": real_quote}],
    ]

    def fake_post(url: str, **kwargs: object) -> object:
        payload = calls.pop(0)

        class Response:
            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return {
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps({"text": "Draft.", "citations": payload})
                            }
                        }
                    ]
                }

        return Response()

    from rightofreply import drafter as drafter_module

    monkeypatch.setenv("DRAFTER_API_BASE", "http://drafter.test/v1")
    monkeypatch.setenv("DRAFTER_API_KEY", "test-key")  # noqa: S105 - fixture, not a secret
    monkeypatch.setattr(drafter_module.httpx, "post", fake_post)

    result = run_draft_pending(embedder=DeterministicEmbedder())
    assert result.refusals == 1
    assert result.drafts_created == 1
    assert fetch_all("SELECT count(*) AS n FROM drafts")[0]["n"] == 1
    drafted_flag = fetch_all("SELECT review_state FROM flags WHERE id = %s", (second_flag_id,))[0]
    assert drafted_flag["review_state"] == "drafted"
    refused_flag = fetch_all("SELECT review_state FROM flags WHERE id = %s", (first_flag_id,))[0]
    assert refused_flag["review_state"] == "confirmed"


def test_no_retrievable_coverage_refusal(monkeypatch: pytest.MonkeyPatch) -> None:
    """Below the similarity floor the drafter is never invoked — a refusal
    draft row records why (ticket 11's refusal states). The flag stays
    `confirmed` (ticket 19): a refusal is not a draft, there is nothing to
    review, and staying `confirmed` is what re-queues the flag."""
    flag_id = seed_world()
    _confirm_flag(flag_id)
    # Empty the news corpus: news retrieval comes back genuinely empty — the
    # exact state `no-retrievable-coverage` exists for. (The org corpus
    # alone cannot ground a right-of-reply about what was said.)
    with _connect() as conn:
        conn.execute("DELETE FROM chunks WHERE corpus = 'news'")
    result = run_draft_pending(embedder=DeterministicEmbedder())
    assert result.refusals == 1
    assert result.drafts_created == 0
    refusal = fetch_all("SELECT refusal_state FROM drafts ORDER BY id DESC LIMIT 1")[0]
    assert refusal["refusal_state"] == "no-retrievable-coverage"
    flag = fetch_all("SELECT review_state FROM flags WHERE id = %s", (flag_id,))[0]
    assert flag["review_state"] == "confirmed"


def test_refused_flag_is_retried_when_coverage_appears(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ticket 19's core defect: a refusal row must not block its own retry.
    After a `no-retrievable-coverage` refusal, new coverage (a re-ingested,
    re-embedded article) means the next run drafts the flag — and the new
    draft is a new version alongside the refusal history."""
    flag_id = seed_world()
    _confirm_flag(flag_id)
    with _connect() as conn:
        conn.execute("DELETE FROM chunks WHERE corpus = 'news'")
    assert run_draft_pending(embedder=DeterministicEmbedder()).refusals == 1

    # Coverage appears: re-ingest the article with a newer timestamp (the
    # update-reset path resets it to `stored`), re-embed, re-confirm.
    store_articles(
        [
            ArticleRecord(
                source_id="guardian",
                url="https://example.test/mention",
                published_at=T,
                updated_at=datetime(2026, 12, 2, 9, 0, 0, tzinfo=UTC),
                attribution="Test Byline",
                headline="Fairfield Civic Trust demands answers over housing record",
                body_text=NEWS_BODY,
            )
        ]
    )
    _embed_all(DeterministicEmbedder())
    _confirm_flag(flag_id)

    chunk_rows = fetch_all("SELECT id, seq FROM chunks WHERE corpus = 'news' ORDER BY seq")
    body_chunk_id = next(r["id"] for r in chunk_rows if r["seq"] == 1)
    _fake_drafter(
        monkeypatch,
        [
            {
                "chunk_id": body_chunk_id,
                "cited_text": "The council says the Fairfield Civic Trust was consulted",
            }
        ],
    )
    result = run_draft_pending(embedder=DeterministicEmbedder())
    assert result.drafts_created == 1
    versions = fetch_all(
        "SELECT version, refusal_state FROM drafts WHERE flag_id = %s ORDER BY version",
        (flag_id,),
    )
    # Refusal history preserved; the draft is the next version.
    assert [(v["version"], v["refusal_state"]) for v in versions] == [
        (1, "no-retrievable-coverage"),
        (2, "none"),
    ]
    flag = fetch_all("SELECT review_state FROM flags WHERE id = %s", (flag_id,))[0]
    assert flag["review_state"] == "drafted"


def test_refusal_rerun_with_unchanged_state_mints_nothing() -> None:
    """Ticket 19's idempotence question, decided: an unchanged re-run does not
    mint a refusal version every run — the guard skips a refusal already made
    since the flag's last review act. A re-confirm (bumping `reviewed_at`) is
    the retry trigger that mints the next version."""
    flag_id = seed_world()
    _confirm_flag(flag_id)
    with _connect() as conn:
        conn.execute("DELETE FROM chunks WHERE corpus = 'news'")
    first = run_draft_pending(embedder=DeterministicEmbedder())
    assert first.refusals == 1
    second = run_draft_pending(embedder=DeterministicEmbedder())
    assert second.refusals == 0
    assert second.drafts_created == 0
    assert fetch_all("SELECT count(*) AS n FROM drafts")[0]["n"] == 1

    # Re-confirming the flag is the human retry trigger: the next run mints
    # the next refusal version (the corpus is still empty).
    _confirm_flag(flag_id)
    third = run_draft_pending(embedder=DeterministicEmbedder())
    assert third.refusals == 1
    versions = fetch_all(
        "SELECT version, refusal_state FROM drafts WHERE flag_id = %s ORDER BY version",
        (flag_id,),
    )
    assert [(v["version"], v["refusal_state"]) for v in versions] == [
        (1, "no-retrievable-coverage"),
        (2, "no-retrievable-coverage"),
    ]


def test_rerun_is_idempotent(monkeypatch: pytest.MonkeyPatch) -> None:
    flag_id = seed_world()
    _confirm_flag(flag_id)
    chunk_rows = fetch_all("SELECT id, seq FROM chunks WHERE corpus = 'news' ORDER BY seq")
    body_chunk_id = next(r["id"] for r in chunk_rows if r["seq"] == 1)
    _fake_drafter(
        monkeypatch,
        [
            {
                "chunk_id": body_chunk_id,
                "cited_text": "The council says the Fairfield Civic Trust was consulted",
            }
        ],
    )
    assert run_draft_pending(embedder=DeterministicEmbedder()).drafts_created == 1
    # Second run: the flag is `drafted`, its draft is unapproved — the pending
    # query excludes flags that already have an unapproved draft.
    second = run_draft_pending(embedder=DeterministicEmbedder())
    assert second.drafts_created == 0
    assert fetch_all("SELECT count(*) AS n FROM drafts")[0]["n"] == 1


def test_approval_records_per_version() -> None:
    flag_id = seed_world()
    _confirm_flag(flag_id)
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO drafts (flag_id, version, text, refusal_state)
            VALUES (%s, 1, 'Draft text.', 'none')
            """,
            (flag_id,),
        )
    draft = fetch_all("SELECT id FROM drafts ORDER BY id DESC LIMIT 1")[0]
    with _connect() as conn:
        conn.execute("UPDATE drafts SET approved_at = now() WHERE id = %s", (draft["id"],))
    row = fetch_all("SELECT approved_at FROM drafts WHERE id = %s", (draft["id"],))[0]
    assert row["approved_at"] is not None


def test_refusal_row_is_not_approvable() -> None:
    """A refusal row records why the drafter was never invoked — there is no
    draft there to approve (422 refusal_not_approvable)."""
    from fastapi.testclient import TestClient

    from rightofreply.app import create_app
    from tests.conftest import OPERATOR_TOKEN

    flag_id = seed_world()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO drafts (flag_id, version, text, refusal_state)
            VALUES (%s, 1, '', 'no-retrievable-coverage')
            """,
            (flag_id,),
        )
    refusal_id = fetch_all("SELECT id FROM drafts ORDER BY id DESC LIMIT 1")[0]["id"]

    with TestClient(create_app()) as client:
        response = client.post(
            f"/drafts/{refusal_id}/approve",
            headers={"Authorization": f"Bearer {OPERATOR_TOKEN}"},
        )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "refusal_not_approvable"


def test_policy_floor_refusal_and_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    flag = seed_world()
    _confirm_flag(flag)
    model = DeterministicEmbedder()
    monkeypatch.delenv("DRAFTER_API_BASE", raising=False)
    assert run_draft_pending(org_floor=1.1, embedder=model).refusals == 1
    assert run_draft_pending(org_floor=1.1, embedder=model).refusals == 0
    assert fetch_all("SELECT refusal_state FROM drafts") == [{"refusal_state": "no-org-position"}]
    _confirm_flag(flag)
    org = fetch_all("SELECT id FROM chunks WHERE corpus = 'org'")[0]
    _fake_drafter(monkeypatch, [{"chunk_id": org["id"], "cited_text": "Partnership"}])
    assert run_draft_pending(embedder=model).drafts_created == 1
    assert fetch_all("SELECT version FROM drafts WHERE refusal_state = 'none'") == [{"version": 2}]


def test_cited_article_update_preserves_history(monkeypatch, client, auth_headers) -> None:
    flag = seed_world()
    _confirm_flag(flag)
    model = DeterministicEmbedder()
    body = fetch_all("SELECT id FROM chunks WHERE corpus = 'news' AND seq = 1")[0]
    quote = "Housing plans in Fairfield"
    _fake_drafter(monkeypatch, [{"chunk_id": body["id"], "cited_text": quote}])
    assert run_draft_pending(embedder=model).drafts_created == 1
    draft = fetch_all("SELECT id FROM drafts")[0]
    url = f"/drafts/{draft['id']}/approve"
    assert client.post(url, headers=auth_headers).status_code == 200
    assert client.post(url, headers=auth_headers).status_code == 409
    with _connect() as conn:
        conn.execute("UPDATE articles SET status = 'stored', body_text = 'Revised housing plan'")
    _embed_all(model)
    history = fetch_all(
        """SELECT c.text, c.archived, d.approved_at FROM draft_citations dc
           JOIN chunks c ON c.id = dc.chunk_id JOIN drafts d ON d.id = dc.draft_id"""
    )
    assert history[0]["archived"] and quote in history[0]["text"]
    assert history[0]["approved_at"] is not None
    # A real quote from an archived chunk cannot ground another draft.
    _confirm_flag(flag)
    result = run_draft_pending(embedder=model)
    assert result.refusals == 1 and result.drafts_created == 0


def test_empty_citations_are_a_per_flag_refusal(monkeypatch) -> None:
    _confirm_flag(seed_world())
    _fake_drafter(monkeypatch, [])
    assert run_draft_pending(embedder=DeterministicEmbedder()).refusals == 1
    assert not fetch_all("SELECT id FROM drafts")
