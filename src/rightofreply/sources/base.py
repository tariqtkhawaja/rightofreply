"""The uniform Source shape (ticket 07).

A source is config-declared: kind, terms tier, attribution, cadence, retention
flags. One ingest interface — `SourceClient.fetch_since(cursor)` returns
normalized `ArticleRecord`s or raises. Cursor semantics belong to the caller
(the ingest runner); success-only advance is enforced there, never here.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class Source:
    """The declared register entry. The declaration is the terms compliance
    record: what this source's tier permits is stated here, in one place."""

    source_id: str
    kind: str              # e.g. "api"
    terms_tier: str        # e.g. "open-platform-non-commercial"
    attribution: str       # required attribution string
    cadence: str           # declared-but-unscheduled until ticket 02
    store_full_text: bool  # retention flag derived from terms tier
    store_url: bool
    client: "SourceClient"


@dataclass(frozen=True)
class ArticleRecord:
    """Normalized article — the only thing the store ever accepts."""

    source_id: str
    url: str
    published_at: datetime | None
    updated_at: datetime | None
    attribution: str
    headline: str
    body_text: str


class SourceFetchError(RuntimeError):
    """A pull failed. The ingest runner logs it loudly and records unknown
    coverage — never a synthesized "all clear" (ticket 09)."""


class SourceClient(Protocol):
    """One ingest interface. `cursor` is the source's own cursor value
    (opaque here; meaningful to the client and the cursors table)."""

    def fetch_since(self, cursor: str | None) -> list[ArticleRecord]: ...
