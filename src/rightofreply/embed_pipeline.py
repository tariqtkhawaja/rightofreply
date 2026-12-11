"""Chunk+Embed stage (ticket 09, stage 2): stored articles → chunks → vectors.

Idempotence (ticket 09's pinned requirement): re-running chunks+embeds
nothing new; an article whose update reset it to `stored` gets its old chunks
replaced and is re-embedded. Embeddings carry per-row model/dimensions, so a
config change re-embeds by table operation. The whole stage is one
transaction per article — an article is never left half-chunked.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Any

from psycopg import Connection

from rightofreply.chunking import chunk_news_article
from rightofreply.db import connect, fetch_all
from rightofreply.embedder import DIMENSIONS, Embedder, EmbeddingError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EmbedRunResult:
    articles_chunked: int
    chunks_created: int
    chunks_replaced: int
    embedded: int


class _RunAccumulator:
    """Mutable counter; converts to the frozen result at the end."""

    def __init__(self) -> None:
        self.articles_chunked = 0
        self.chunks_created = 0
        self.chunks_replaced = 0
        self.embedded = 0

    def freeze(self) -> EmbedRunResult:
        return EmbedRunResult(
            articles_chunked=self.articles_chunked,
            chunks_created=self.chunks_created,
            chunks_replaced=self.chunks_replaced,
            embedded=self.embedded,
        )


def pending_articles() -> list[dict[str, Any]]:
    """Articles in `stored` state — the stage's work queue."""
    return fetch_all(
        """
        SELECT id, source_id, headline, body_text
          FROM articles
         WHERE status = 'stored'
         ORDER BY id
        """
    )


def _replace_chunks(
    conn: Connection[dict[str, Any]], article_id: int, headline: str, body_text: str
) -> tuple[int, int]:
    """Archive cited chunks, delete the rest, re-chunk, insert.
    Returns (chunks_replaced, chunks_created)."""
    archived = conn.execute(
        """
        UPDATE chunks c SET archived = true
         WHERE article_id = %s AND NOT archived
           AND EXISTS (SELECT 1 FROM draft_citations d WHERE d.chunk_id = c.id)
        """,
        (article_id,),
    ).rowcount
    deleted = conn.execute(
        "DELETE FROM chunks WHERE article_id = %s AND NOT archived", (article_id,)
    ).rowcount
    specs = chunk_news_article(headline, body_text)
    for spec in specs:
        conn.execute(
            """
            INSERT INTO chunks (corpus, article_id, seq, headline, text)
            VALUES ('news', %s, %s, %s, %s)
            """,
            (article_id, spec.seq, spec.headline, spec.text),
        )
    return archived + deleted, len(specs)


def run_embed_pending(embedder: Embedder | None = None) -> EmbedRunResult:
    """Chunk+embed every `stored` article; advance them to `embedded`."""
    embedder = embedder or Embedder()
    articles = pending_articles()
    acc = _RunAccumulator()
    if not articles:
        return acc.freeze()

    for article in articles:
        # Per-article transaction: never half-chunked.
        with connect() as conn:
            replaced, created = _replace_chunks(
                conn, article["id"], article["headline"], article["body_text"]
            )
            rows = conn.execute(
                "SELECT id, text FROM chunks WHERE article_id = %s AND NOT archived ORDER BY seq",
                (article["id"],),
            ).fetchall()
            texts = [row["text"] for row in rows]
            chunk_ids = [row["id"] for row in rows]
            try:
                vectors = embedder.embed(texts)
            except EmbeddingError:
                # Loud failure; transaction rolls back; status stays `stored`.
                logger.exception("Embedding failed for article %s", article["id"])
                raise
            model = os.environ.get("EMBEDDING_MODEL", "text-embedding-3-small")
            for chunk_id, vector in zip(chunk_ids, vectors, strict=True):
                conn.execute(
                    """
                    INSERT INTO embeddings (chunk_id, embedding, model, dimensions)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (chunk_id) DO UPDATE
                       SET embedding = EXCLUDED.embedding,
                           model = EXCLUDED.model,
                           dimensions = EXCLUDED.dimensions,
                           embedded_at = now()
                    """,
                    (chunk_id, vector, model, DIMENSIONS),
                )
            conn.execute(
                """
                UPDATE articles
                   SET status = 'embedded', state_changed_at = now()
                 WHERE id = %s
                """,
                (article["id"],),
            )
        acc.articles_chunked += 1
        acc.chunks_created += created
        acc.chunks_replaced += replaced
        acc.embedded += len(chunk_ids)
    return acc.freeze()
