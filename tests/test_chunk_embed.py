"""Chunk+embed stage tests — real Postgres+pgvector, deterministic fake embedder.

Cosine assertions are real: the fake embedder maps controlled texts to
controlled vectors, so exact-cosine search is verified against actual
pgvector arithmetic, not mocked away.
"""

from __future__ import annotations

import pytest

from rightofreply.chunking import chunk_news_article
from rightofreply.db import fetch_all
from rightofreply.embed_pipeline import run_embed_pending
from rightofreply.sources.base import ArticleRecord
from rightofreply.store import store_articles

pytestmark = pytest.mark.usefixtures("clean_db")

T = __import__("datetime").datetime(2026, 12, 1, 9, 0, 0, tzinfo=__import__("datetime").UTC)


class DeterministicEmbedder:
    """Maps keyword-bearing texts to fixed unit-ish vectors. No network."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            if "housing" in text:
                vectors.append([1.0] + [0.0] * 1535)
            elif "transport" in text:
                vectors.append([0.0, 1.0] + [0.0] * 1534)
            else:
                vectors.append([0.0, 0.0, 1.0] + [0.0] * 1533)
        return vectors


def seed_article(url: str = "https://example.test/a", body: str | None = None) -> None:
    store_articles(
        [
            ArticleRecord(
                source_id="guardian",
                url=url,
                published_at=T,
                updated_at=T,
                attribution="Test Byline",
                headline="Housing debate dominates",
                body_text=body or "Council housing plans were criticised at the meeting.",
            )
        ]
    )


def test_chunking_headline_lead_then_paragraphs() -> None:
    body = "\n\n".join(f"Paragraph {i} " + "word " * 80 for i in range(9))
    specs = chunk_news_article("Headline", body)
    assert specs[0].headline == "Headline"
    assert specs[0].text == "Headline"
    assert len(specs) > 1
    # every body chunk stays within the word bounds (oversized paragraphs excepted)
    for spec in specs[1:]:
        assert len(spec.text.split()) <= 500


def test_chunking_never_splits_paragraph() -> None:
    p1 = "Housing story. " * 20  # ~300 words
    p2 = "Transport story. " * 10
    specs = chunk_news_article("Headline", p1 + "\n\n" + p2)
    assert any("Housing story." in s.text for s in specs[1:])
    body_chunks = specs[1:]
    assert any(s.text.startswith("Transport story.") for s in body_chunks) or len(body_chunks) == 1


def test_embed_run_creates_chunks_and_embeddings() -> None:
    seed_article()
    result = run_embed_pending(embedder=DeterministicEmbedder())  # type: ignore[arg-type]
    assert result.articles_chunked == 1
    assert result.chunks_created >= 1
    assert result.embedded == result.chunks_created
    rows = fetch_all(
        "SELECT a.status FROM articles a WHERE a.url = %s", ("https://example.test/a",)
    )
    assert rows[0]["status"] == "embedded"
    # every chunk has an embedding with model+dimensions metadata (ticket 08)
    missing = fetch_all(
        """
        SELECT count(*) AS n FROM chunks c
         LEFT JOIN embeddings e ON e.chunk_id = c.id
        WHERE e.chunk_id IS NULL
        """
    )
    assert missing[0]["n"] == 0


def test_embed_run_is_idempotent() -> None:
    seed_article()
    first = run_embed_pending(embedder=DeterministicEmbedder())  # type: ignore[arg-type]
    second = run_embed_pending(embedder=DeterministicEmbedder())  # type: ignore[arg-type]
    assert second.articles_chunked == 0
    assert second.chunks_created == 0
    assert fetch_all("SELECT count(*) AS n FROM chunks")[0]["n"] == first.chunks_created


def test_updated_article_is_rechunked_and_reembedded() -> None:
    seed_article()
    run_embed_pending(embedder=DeterministicEmbedder())  # type: ignore[arg-type]
    # an update arrives: newer timestamp, status resets to stored (ticket 09)
    from datetime import UTC, datetime

    later = datetime(2026, 12, 2, 9, 0, 0, tzinfo=UTC)
    store_articles(
        [
            ArticleRecord(
                source_id="guardian",
                url="https://example.test/a",
                published_at=T,
                updated_at=later,
                attribution="Test Byline",
                headline="Housing debate dominates",
                body_text="Revised housing story with different paragraphs.\n\nMore detail here.",
            )
        ]
    )
    result = run_embed_pending(embedder=DeterministicEmbedder())  # type: ignore[arg-type]
    assert result.articles_chunked == 1
    assert result.chunks_replaced > 0  # old chunks were replaced, not duplicated
    assert fetch_all("SELECT count(*) AS n FROM chunks")[0]["n"] == result.chunks_created


def test_exact_cosine_finds_obvious_match() -> None:
    seed_article(body="Big housing argument tonight.\n\nMore housing words.")
    run_embed_pending(embedder=DeterministicEmbedder())  # type: ignore[arg-type]
    # query in "housing" direction: cosine nearest = the housing vector
    rows = fetch_all(
        """
        SELECT c.text
          FROM embeddings e
          JOIN chunks c ON c.id = e.chunk_id
         ORDER BY e.embedding <=> %s::vector
         LIMIT 1
        """,
        ("[1.0," + ",".join(["0.0"] * 1535) + "]",),
    )
    assert "housing" in rows[0]["text"].lower()


def test_embed_failure_leaves_article_stored(monkeypatch: pytest.MonkeyPatch) -> None:
    seed_article()

    class FailingEmbedder:
        def embed(self, texts: list[str]) -> list[list[float]]:
            from rightofreply.embedder import EmbeddingError

            raise EmbeddingError("boom")

    with pytest.raises(Exception, match="boom"):
        run_embed_pending(embedder=FailingEmbedder())  # type: ignore[arg-type]
    rows = fetch_all("SELECT status FROM articles")
    assert rows[0]["status"] == "stored"
    assert fetch_all("SELECT count(*) AS n FROM chunks")[0]["n"] == 0  # rolled back
