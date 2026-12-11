"""Classify+Flag stage (ticket 09, stage 3): `embedded` articles → verdicts → flags.

Idempotence (ticket 09's pinned requirement, carried through every stage):
re-running classifies nothing new; an article whose update reset it to
`embedded` gets re-classified — its unresolved (`raised`) flags are replaced
while reviewed flags (confirmed/dismissed/drafted) survive as history.

Per-article transactions: an article is never left half-classified. A Tier-2
failure (endpoint down, unverifiable quote) rolls back and leaves the article
`embedded` — state always says what happened.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from psycopg import Connection

from rightofreply.classification_config import CLASSIFICATION_CONFIG, ClassificationConfig
from rightofreply.classifier import (
    CauseVerdict,
    ClassifierError,
    DirectMention,
    classify_causes,
    find_direct_mentions,
)
from rightofreply.db import connect, fetch_all

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ClassifyRunResult:
    articles_classified: int
    flags_raised: int
    flags_replaced: int
    cleared: int  # articles classified as not concerning


class _RunAccumulator:
    """Mutable counter; converts to the frozen result at the end."""

    def __init__(self) -> None:
        self.articles_classified = 0
        self.flags_raised = 0
        self.flags_replaced = 0
        self.cleared = 0

    def freeze(self) -> ClassifyRunResult:
        return ClassifyRunResult(
            articles_classified=self.articles_classified,
            flags_raised=self.flags_raised,
            flags_replaced=self.flags_replaced,
            cleared=self.cleared,
        )


def pending_articles() -> list[dict[str, Any]]:
    """Articles in `embedded` state — the stage's work queue."""
    return fetch_all(
        """
        SELECT id, headline, body_text
          FROM articles
         WHERE status = 'embedded'
         ORDER BY id
        """
    )


def _drop_unresolved_flags(conn: Connection[dict[str, Any]], article_id: int) -> int:
    """Delete `raised` flags (unresolved machine output); reviewed flags are
    history and survive re-classification (ticket 09's review lifecycle)."""
    row = conn.execute(
        "SELECT count(*) AS n FROM flags WHERE article_id = %s AND review_state = 'raised'",
        (article_id,),
    ).fetchone()
    conn.execute(
        "DELETE FROM flags WHERE article_id = %s AND review_state = 'raised'", (article_id,)
    )
    return row["n"] if row else 0


def _raise_flag(
    conn: Connection[dict[str, Any]],
    article_id: int,
    tier: str,
    matched_terms: tuple[str, ...],
    supporting_quote: str,
) -> None:
    """Insert one flag. The direct-mention quote is mechanically extracted and
    the cause quote is verified by the classifier, so `quote_verified` is TRUE
    on every row this stage writes — a flag never carries unverified evidence.
    The UNIQUE constraint makes a re-run of the same verdict idempotent."""
    conn.execute(
        """
        INSERT INTO flags (article_id, tier, matched_terms, supporting_quote, quote_verified)
        VALUES (%s, %s, %s, %s, TRUE)
        ON CONFLICT (article_id, tier, supporting_quote) DO NOTHING
        """,
        (article_id, tier, list(matched_terms), supporting_quote),
    )


def _classify_article(
    conn: Connection[dict[str, Any]],
    article: dict[str, Any],
    config: ClassificationConfig,
    acc: _RunAccumulator,
) -> None:
    """One article's classification inside an open transaction."""
    replaced = _drop_unresolved_flags(conn, article["id"])
    acc.flags_replaced += replaced

    concerns = False
    raised = 0

    # Tier 1: direct mentions — deterministic, runs regardless of Tier 2.
    mention: DirectMention | None = find_direct_mentions(
        article["headline"], article["body_text"], config
    )
    if mention is not None:
        # A direct mention is definitive: the article concerns the org. Tier 2
        # is skipped — no LLM call needed, so direct-mention classification
        # works without a classifier key.
        concerns = True
        _raise_flag(
            conn,
            article["id"],
            "direct-mention",
            mention.matched_terms,
            mention.supporting_quote,
        )
        raised += 1
    else:
        # Tier 2: causes — LLM verdict with a verified supporting quote.
        verdict: CauseVerdict | None = classify_causes(
            article["headline"], article["body_text"], config
        )
        if verdict is not None and verdict.concerns:
            concerns = True
            _raise_flag(
                conn,
                article["id"],
                "cause",
                verdict.matched_terms,
                verdict.supporting_quote,
            )
            raised += 1

    conn.execute(
        """
        UPDATE articles
           SET classified_concerns = %s,
               status = CASE WHEN %s THEN 'flagged' ELSE 'classified' END,
               state_changed_at = now()
         WHERE id = %s
        """,
        (concerns, concerns, article["id"]),
    )
    acc.articles_classified += 1
    acc.flags_raised += raised
    if not concerns:
        acc.cleared += 1


def run_classify_pending(config: ClassificationConfig = CLASSIFICATION_CONFIG) -> ClassifyRunResult:
    """Classify every `embedded` article; raise flags for concerns; advance
    articles to `classified` (clear) or `flagged` (concerns)."""
    articles = pending_articles()
    acc = _RunAccumulator()
    if not articles:
        return acc.freeze()

    for article in articles:
        # Per-article transaction: never half-classified. A Tier-2 failure
        # (endpoint down, unverifiable quote) rolls back; status stays
        # `embedded` and the failure is loud (ticket 09's failure invariant).
        with connect() as conn:
            try:
                _classify_article(conn, article, config, acc)
            except ClassifierError:
                logger.exception("Classification failed for article %s", article["id"])
                raise
    return acc.freeze()
