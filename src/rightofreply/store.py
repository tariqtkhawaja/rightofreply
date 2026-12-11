"""Store stage (ticket 09): normalize into the `articles` spine.

Idempotent by construction — the re-running-is-always-safe invariant:

- new URL  -> INSERT, status `stored`
- same URL, newer `updated_at` -> UPDATE content + reset status to `stored`
  (downstream stages re-run; ticket 09's update semantics)
- same URL, unchanged/older timestamp -> no-op (a re-pull changes nothing)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from psycopg import Connection

from rightofreply.db import connect
from rightofreply.sources.base import ArticleRecord


@dataclass(frozen=True)
class StoreOutcome:
    """What the store did — the ingest runner reports this, per article."""

    inserted: int = 0
    updated: int = 0
    unchanged: int = 0

    @property
    def total(self) -> int:
        return self.inserted + self.updated + self.unchanged


def store_article(conn: Connection[dict[str, Any]], record: ArticleRecord) -> str:
    """Store one normalized record inside an open transaction. Returns one of
    `inserted` / `updated` / `unchanged`."""
    existing = conn.execute(
        "SELECT updated_at, published_at FROM articles WHERE url = %s",
        (record.url,),
    ).fetchone()

    if existing is None:
        conn.execute(
            """
            INSERT INTO articles
                (source_id, url, published_at, updated_at, attribution,
                 headline, body_text, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'stored')
            """,
            (
                record.source_id,
                record.url,
                record.published_at,
                record.updated_at,
                record.attribution,
                record.headline,
                record.body_text,
            ),
        )
        return "inserted"

    incoming = record.updated_at or record.published_at
    current = existing["updated_at"] or existing["published_at"]
    if incoming is not None and (current is None or incoming > current):
        conn.execute(
            """
            UPDATE articles
               SET source_id = %s, published_at = %s, updated_at = %s,
                   attribution = %s, headline = %s, body_text = %s,
                   status = 'stored', classified_concerns = NULL,
                   state_changed_at = now()
             WHERE url = %s
            """,
            (
                record.source_id,
                record.published_at,
                record.updated_at,
                record.attribution,
                record.headline,
                record.body_text,
                record.url,
            ),
        )
        return "updated"
    return "unchanged"


def store_articles(records: list[ArticleRecord]) -> StoreOutcome:
    """Store a batch in one transaction; the batch is atomic."""
    outcome = StoreOutcome()
    if not records:
        return outcome
    with connect() as conn:
        for record in records:
            action = store_article(conn, record)
            setattr(outcome, action, getattr(outcome, action) + 1)
    return outcome
