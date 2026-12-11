"""Ingest runner (ticket 09, stage 1): pull from a source, store, advance the
cursor on success only.

Failure invariant: a failed pull logs loudly and leaves the cursor where it
was — unknown coverage is recorded as unknown, never synthesized into an
"all clear". Re-running is always safe (the store dedups).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from rightofreply.db import connect, fetch_all
from rightofreply.store import StoreOutcome, store_articles
from rightofreply.sources.base import Source, SourceFetchError
from rightofreply.sources.guardian import GUARDIAN_SOURCE, next_cursor

logger = logging.getLogger(__name__)

SOURCES: dict[str, Source] = {GUARDIAN_SOURCE.source_id: GUARDIAN_SOURCE}


@dataclass(frozen=True)
class IngestResult:
    source_id: str
    outcome: StoreOutcome | None   # None when the pull itself failed
    new_cursor: str | None          # cursor after this run
    success: bool


def get_cursor(source_id: str) -> str | None:
    rows = fetch_all(
        "SELECT cursor_value FROM ingestion_cursors WHERE source_id = %s", (source_id,)
    )
    return rows[0]["cursor_value"] if rows else None


def run_ingest(source_id: str) -> IngestResult:
    source = SOURCES.get(source_id)
    if source is None:
        raise KeyError(f"Unknown source: {source_id}")

    cursor = get_cursor(source_id)
    try:
        records = source.client.fetch_since(cursor)
    except SourceFetchError:
        # Loud failure; cursor does not move; unknown coverage stays unknown.
        logger.exception("Ingest failed for source %s; cursor stays at %r", source_id, cursor)
        return IngestResult(
            source_id=source_id, outcome=None, new_cursor=cursor, success=False
        )

    outcome = store_articles(records)

    advanced = next_cursor(records) or cursor
    if advanced and advanced != cursor:
        with connect() as conn:
            conn.execute(
                """
                INSERT INTO ingestion_cursors (source_id, cursor_value)
                VALUES (%s, %s)
                ON CONFLICT (source_id)
                DO UPDATE SET cursor_value = EXCLUDED.cursor_value,
                              advanced_at = now()
                """,
                (source_id, advanced),
            )

    return IngestResult(source_id=source_id, outcome=outcome, new_cursor=advanced, success=True)
