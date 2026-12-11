"""Chunking (ticket 11): structural, per-corpus.

News chunks: a headline lead chunk (headline + any standfirst) followed by
paragraph-boundary chunks of ~300–500 words. Boundaries never split a
paragraph; an oversized paragraph becomes its own chunk (still whole).
Citation metadata (headline, article linkage) rides on every chunk record.
"""

from __future__ import annotations

from dataclasses import dataclass

MIN_WORDS = 300
MAX_WORDS = 500


@dataclass(frozen=True)
class ChunkSpec:
    """One chunk's content + the citation metadata that travels with it."""

    seq: int
    headline: str | None
    text: str


def _paragraphs(body_text: str) -> list[str]:
    return [p.strip() for p in body_text.split("\n\n") if p.strip()]


def _pack(paragraphs: list[str]) -> list[str]:
    """Greedy paragraph packing into ~300–500 word chunks. A paragraph longer
    than MAX_WORDS stands alone (never split mid-paragraph)."""
    chunks: list[str] = []
    current: list[str] = []
    current_words = 0
    for paragraph in paragraphs:
        words = len(paragraph.split())
        if current and current_words + words > MAX_WORDS:
            chunks.append("\n\n".join(current))
            current, current_words = [], 0
        current.append(paragraph)
        current_words += words
        if current_words >= MIN_WORDS:
            chunks.append("\n\n".join(current))
            current, current_words = [], 0
    if current:
        chunks.append("\n\n".join(current))
    return chunks


def chunk_news_article(headline: str, body_text: str) -> list[ChunkSpec]:
    """Headline lead chunk first, then packed body chunks. Zero body text
    yields just the lead."""
    specs: list[ChunkSpec] = [ChunkSpec(seq=0, headline=headline, text=headline)]
    packed = _pack(_paragraphs(body_text))
    for i, chunk_text in enumerate(packed, start=1):
        specs.append(ChunkSpec(seq=i, headline=None, text=chunk_text))
    return specs
