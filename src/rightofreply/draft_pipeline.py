"""Draft stage (ticket 09, stage 4): confirmed flags → cited drafts.

The product stage. Given a `confirmed` flag, retrieve grounding chunks
(ticket 11's task-shaped retrieval: news top ~5 + org top ~3, exact cosine),
invoke the toolless drafter behind ticket 10's defences, mechanically verify
every claimed citation against the source chunk, and store the draft for human
review.

Idempotence (ticket 09's pinned requirement, carried through every stage):
re-running drafts nothing new — only confirmed flags without an unapproved
draft are processed. A verified draft advances its flag `confirmed → drafted`;
approval is a separate human act (`POST /drafts/{id}/approve`), recorded per
version. Refusal states per ticket 11: below the similarity floor, no draft is
attempted — the drafter LLM is never invoked on empty retrieval, a refusal row
records why (ticket 19: the flag stays `confirmed` — the refusal re-queues the
flag, and an unchanged re-run re-mints nothing), and the run continues with the
remaining flags (a fabricated citation is a per-flag outcome, not an
infrastructure failure; `DrafterError` stays reserved for the drafter being
unreachable, which fails the run loudly).

Mechanical gate: a draft whose every citation fails verification is refused —
nothing stored for that flag, which stays `confirmed` (the next run retries it),
and the run continues with the remaining flags.

Per-flag transactions: a flag is never left half-drafted.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from os import getenv
from typing import Any

from psycopg import Connection

from rightofreply.db import connect, fetch_all
from rightofreply.drafter import DrafterError, DraftOutput, draft_response

logger = logging.getLogger(__name__)

# Ticket 11's mechanical similarity floors — below floor ⇒ refusal state, the
# drafter is never invoked. Config-declared (env), like every other limit.
NEWS_FLOOR_ENV = "RIGHTOFREPLY_DRAFT_NEWS_FLOOR"
ORG_FLOOR_ENV = "RIGHTOFREPLY_DRAFT_ORG_FLOOR"
DEFAULT_NEWS_FLOOR = 0.30
DEFAULT_ORG_FLOOR = 0.30
NEWS_TOP = 5
ORG_TOP = 3


@dataclass(frozen=True)
class DraftRunResult:
    flags_drafted: int
    drafts_created: int
    refusals: int
    citations_verified: int


class _RunAccumulator:
    def __init__(self) -> None:
        self.flags_drafted = 0
        self.drafts_created = 0
        self.refusals = 0
        self.citations_verified = 0

    def freeze(self) -> DraftRunResult:
        return DraftRunResult(
            flags_drafted=self.flags_drafted,
            drafts_created=self.drafts_created,
            refusals=self.refusals,
            citations_verified=self.citations_verified,
        )


def pending_flags() -> list[dict[str, Any]]:
    """Confirmed flags with no unapproved draft — the stage's work queue.
    A re-run re-drafts nothing.

    Refusal rows (ticket 19) are not drafts and do not block: a refused flag
    is `confirmed` with the refusal as history, so it re-enters the queue on
    the next run. The idempotence guard is the flag's own state: a refusal
    stored since the flag's last review act keeps the flag `confirmed`, and
    `_store_refusal` below skips re-minting the same refusal every run —
    a re-confirm (which bumps `reviewed_at`) is the retry trigger."""
    return fetch_all(
        """
        SELECT f.id, f.supporting_quote, f.article_id,
               a.headline AS article_headline
          FROM flags f
          JOIN articles a ON a.id = f.article_id
         WHERE f.review_state = 'confirmed'
           AND NOT EXISTS (
               SELECT 1 FROM drafts d
                WHERE d.flag_id = f.id
                  AND d.refusal_state = 'none'
                  AND d.approved_at IS NULL
           )
         ORDER BY f.id
        """
    )


def _floors() -> tuple[float, float]:
    def _get(env: str, default: float) -> float:
        raw = getenv(env, "")
        try:
            return float(raw) if raw else default
        except ValueError:
            return default

    return _get(NEWS_FLOOR_ENV, DEFAULT_NEWS_FLOOR), _get(ORG_FLOOR_ENV, DEFAULT_ORG_FLOOR)


def _retrieve(
    conn: Connection[dict[str, Any]],
    query_embedding: list[float],
    corpus: str,
    top: int,
    floor: float,
) -> list[dict[str, Any]]:
    """Ticket 11's task-shaped retrieval: exact cosine (no vector index at
    MVP), indexable query form, similarity floor applied mechanically."""
    return conn.execute(
        """
        SELECT c.id, c.corpus, c.headline, c.text,
               (e.embedding <=> %s::vector) AS distance
          FROM chunks c
          JOIN embeddings e ON e.chunk_id = c.id
         WHERE c.corpus = %s AND NOT c.archived
           AND (e.embedding <=> %s::vector) <= %s
         ORDER BY e.embedding <=> %s::vector, c.id
         LIMIT %s
        """,
        (
            str(query_embedding),
            corpus,
            str(query_embedding),
            1.0 - floor,
            str(query_embedding),
            top,
        ),
    ).fetchall()


def _verify_citations(
    chunks: list[dict[str, Any]], output: DraftOutput
) -> list[tuple[int | None, str, str, bool]]:
    """The citation gate, part 2: every claimed citation is verified against
    the actual chunk — the cited text must appear in that chunk. Returns
    (chunk_id, corpus, cited_text, verified) rows; a fabricated citation (the
    chunk it names wasn't retrieved) is stored UNVERIFIED so review sees it —
    a fabricated citation is evidence, not noise to drop."""
    rows: list[tuple[int | None, str, str, bool]] = []
    by_id = {chunk["id"]: chunk for chunk in chunks}
    for citation in output.citations:
        chunk = by_id.get(citation.chunk_id)
        if chunk is None:
            logger.error("Drafter cited unknown chunk %s — storing UNVERIFIED.", citation.chunk_id)
            rows.append((None, "unknown", citation.cited_text, False))
            continue
        verified = citation.cited_text.strip().casefold() in chunk["text"].casefold()
        rows.append((citation.chunk_id, chunk["corpus"], citation.cited_text, verified))
    return rows


def _next_version(conn: Connection[dict[str, Any]], flag_id: int) -> int:
    row = conn.execute(
        "SELECT coalesce(max(version), 0) AS v FROM drafts WHERE flag_id = %s", (flag_id,)
    ).fetchone()
    return (row["v"] if row else 0) + 1


def _store_refusal(conn: Connection[dict[str, Any]], flag_id: int, refusal_state: str) -> bool:
    """A refusal is recorded as a draft row with the refusal state and no
    citations — reviewable history of why the drafter was never invoked
    (ticket 11's two distinct refusal states).

    The flag stays `confirmed` (ticket 19's state decision): a refusal is not
    a draft, there is nothing to review, and `drafted` would be a lie. The
    refusal must not block its own retry, which also means it must not be
    re-minted on every unchanged re-run (run-idempotence, ticket 09): returns
    False — writing nothing — when the flag's latest row is already this
    refusal, made since the flag's last review act. A re-confirm bumps
    `reviewed_at` and is the retry trigger that mints the next version."""
    row = conn.execute(
        """
        SELECT d.refusal_state AS refusal_state
          FROM drafts d
          JOIN flags f ON f.id = d.flag_id
         WHERE d.flag_id = %s
           AND d.created_at >= coalesce(f.reviewed_at, '-infinity'::timestamptz)
         ORDER BY d.created_at DESC, d.id DESC
         LIMIT 1
        """,
        (flag_id,),
    ).fetchone()
    if row is not None and row["refusal_state"] == refusal_state:
        # Latest post-review row is already a refusal — unchanged state, the
        # re-run records nothing new. The refusal history stays reviewable.
        return False
    version = _next_version(conn, flag_id)
    conn.execute(
        """
        INSERT INTO drafts (flag_id, version, text, refusal_state)
        VALUES (%s, %s, %s, %s)
        """,
        (flag_id, version, "", refusal_state),
    )
    return True


def _advance_flag(conn: Connection[dict[str, Any]], flag_id: int) -> None:
    """A flag whose *draft* is stored advances `confirmed → drafted`. Refusals
    never advance (ticket 19): a refusal is not a draft, there is nothing to
    review, and the flag staying `confirmed` is what re-queues it."""
    conn.execute(
        """
        UPDATE flags SET review_state = 'drafted', reviewed_at = now()
         WHERE id = %s AND review_state = 'confirmed'
        """,
        (flag_id,),
    )


def _draft_flag(
    conn: Connection[dict[str, Any]],
    flag: dict[str, Any],
    acc: _RunAccumulator,
    query_embed: Any,
    news_floor: float,
    org_floor: float,
) -> None:
    """One flag's drafting inside an open transaction."""
    query_text = f"{flag['article_headline']}\n\n{flag['supporting_quote']}"
    query_embedding = query_embed(query_text)

    # Ticket 11: news top ~5 + org top ~3, retrieved in parallel-shaped form.
    news = _retrieve(conn, query_embedding, "news", NEWS_TOP, news_floor)
    org = _retrieve(conn, query_embedding, "org", ORG_TOP, org_floor)

    if not news or not org:
        reason = "no-org-position" if news else "no-retrievable-coverage"
        if _store_refusal(conn, flag["id"], reason):
            acc.refusals += 1
        return

    # The drafter never writes to the DB; its output is untrusted until the
    # citation gate verifies it (ticket 10/11).
    output = draft_response(
        flag["supporting_quote"],
        [(chunk["corpus"], chunk["id"], chunk["text"]) for chunk in news + org],
    )
    citation_rows = _verify_citations(news + org, output)
    if not any(row[3] for row in citation_rows):
        # The mechanical gate: a draft with no *verified* citation is rejected
        # outright — nothing is stored (ticket 11: zero-citation drafts are
        # rejected mechanically; an unverifiable citation is not a citation).
        # This is a per-flag mechanical outcome, not an infrastructure
        # failure: the flag stays `confirmed` (the next run retries it) and
        # the run continues with the remaining flags. DrafterError stays
        # reserved for the drafter being unreachable.
        logger.error(
            "Every citation failed verification for flag %s; refusing the draft.", flag["id"]
        )
        acc.refusals += 1
        return

    version = _next_version(conn, flag["id"])
    cursor = conn.execute(
        """
        INSERT INTO drafts (flag_id, version, text, refusal_state)
        VALUES (%s, %s, %s, 'none')
        RETURNING id
        """,
        (flag["id"], version, output.text),
    ).fetchone()
    if cursor is None:  # pragma: no cover - RETURNING from a fresh INSERT
        raise RuntimeError("Draft insert returned no id.")
    draft_id = cursor["id"]
    for seq, (chunk_id, corpus, cited_text, verified) in enumerate(citation_rows):
        conn.execute(
            """
            INSERT INTO draft_citations
                (draft_id, seq, chunk_id, corpus, cited_text, quote_verified)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (draft_id, seq, chunk_id, corpus, cited_text, verified),
        )
    _advance_flag(conn, flag["id"])
    acc.flags_drafted += 1
    acc.drafts_created += 1
    acc.citations_verified += sum(1 for row in citation_rows if row[3])


def run_draft_pending(
    news_floor: float | None = None,
    org_floor: float | None = None,
    embedder: Any | None = None,
) -> DraftRunResult:
    """Draft every confirmed flag with retrievable coverage; record refusals
    for the rest. The drafter is invoked only behind the retrieval floors.
    `embedder` is injectable (the same seam run_embed_pending exposes) so
    tests share the deterministic model — default is the configured Embedder."""
    flags = pending_flags()
    acc = _RunAccumulator()
    if not flags:
        return acc.freeze()

    if embedder is None:
        from rightofreply.embedder import Embedder

        embedder = Embedder()

    def _query_embed(text: str) -> list[float]:
        vectors = embedder.embed([text])
        return vectors[0]

    env_news, env_org = _floors()
    news_floor = env_news if news_floor is None else news_floor
    org_floor = env_org if org_floor is None else org_floor

    for flag in flags:
        # Per-flag transaction: never half-drafted. A drafter failure rolls
        # back; the flag stays `confirmed` and the failure is loud.
        with connect() as conn:
            try:
                _draft_flag(conn, flag, acc, _query_embed, news_floor, org_floor)
            except DrafterError:
                # The drafter is unreachable — infrastructure failure, loud:
                # this flag rolls back (stays `confirmed`) and the run aborts.
                logger.exception("Drafting failed for flag %s", flag["id"])
                raise
    return acc.freeze()
