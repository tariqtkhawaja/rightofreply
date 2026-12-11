"""Guardian Open Platform adapter — source #1 (tickets 07/09).

The content API's `from-date`/`to-date` window is the cursor: the stored
cursor value is the ISO date the last successful pull reached, advanced only
on success by the ingest runner. Full text (`show-fields=body`), headline,
byline and lastModified are pulled per the open-platform non-commercial tier
declared in the Source register. Any transport/parse failure raises
SourceFetchError — the runner decides what that means, never the client.
"""

from __future__ import annotations

import os
from datetime import date, datetime, timezone

import httpx

from rightofreply.sources.base import ArticleRecord, Source, SourceClient, SourceFetchError

API_BASE_ENV = "GUARDIAN_API_BASE"
API_KEY_ENV = "GUARDIAN_API_KEY"

_DEFAULT_BASE = "https://content.guardianapis.com"
_PAGE_SIZE = 50
# The fields this tier permits us to store (ticket 07's terms register).
_FIELDS = "headline,bodyText,byline,lastModified"


def _api_key() -> str:
    key = os.environ.get(API_KEY_ENV, "").strip()
    if not key:
        raise SourceFetchError(
            f"{API_KEY_ENV} is not set; the Guardian source cannot be pulled."
        )
    return key


def _parse_guardian_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


class GuardianClient:
    """Implementation of SourceClient against the Guardian content API."""

    def __init__(self, http_client: httpx.Client | None = None) -> None:
        self._http_client = http_client

    def fetch_since(self, cursor: str | None) -> list[ArticleRecord]:
        """Pull pages of articles newer than `cursor` (ISO date, or None for
        first pull = earliest available). Raises SourceFetchError on any
        failure — including HTTP errors, missing key, malformed payloads."""
        base = os.environ.get(API_BASE_ENV, _DEFAULT_BASE).rstrip("/")
        params: dict[str, str] = {
            "api-key": _api_key(),
            "page-size": str(_PAGE_SIZE),
            "show-fields": _FIELDS,
            "order-by": "oldest",
        }
        if cursor:
            params["from-date"] = cursor

        records: list[ArticleRecord] = []
        page = 1
        try:
            while True:
                params["page"] = str(page)
                response = self._http("GET", f"{base}/search", params=params)
                payload = response.json()["response"]
                results = payload.get("results", [])
                records.extend(self._to_records(results))
                if page >= payload.get("pages", 1):
                    break
                page += 1
        except httpx.HTTPError as exc:
            raise SourceFetchError(f"Guardian pull failed: {exc}") from exc
        except (KeyError, TypeError, ValueError) as exc:
            raise SourceFetchError(f"Guardian response malformed: {exc}") from exc
        return records

    def _http(self, method: str, url: str, params: dict[str, str]) -> httpx.Response:
        if self._http_client is not None:
            response = self._http_client.request(method, url, params=params)
            response.raise_for_status()
            return response
        with httpx.Client(timeout=30.0) as client:
            response = client.request(method, url, params=params)
            response.raise_for_status()
            return response

    @staticmethod
    def _to_records(results: list[dict]) -> list[ArticleRecord]:
        records: list[ArticleRecord] = []
        for item in results:
            fields = item.get("fields") or {}
            body = fields.get("bodyText")
            headline = fields.get("headline") or item.get("webTitle")
            if not body or not headline:
                # An article without text is not storable full text — skip it
                # rather than store a husk; it stays "unknown coverage" until
                # a pull that has it.
                continue
            records.append(
                ArticleRecord(
                    source_id="guardian",
                    url=item["webUrl"],
                    published_at=_parse_guardian_datetime(item.get("webPublicationDate")),
                    updated_at=_parse_guardian_datetime(fields.get("lastModified")),
                    attribution=fields.get("byline") or GUARDIAN_SOURCE.attribution,
                    headline=headline,
                    body_text=body,
                )
            )
        return records


GUARDIAN_SOURCE = Source(
    source_id="guardian",
    kind="api",
    terms_tier="open-platform-non-commercial",
    attribution="The Guardian",
    cadence="daily",  # declared-but-unscheduled until ticket 02 decides triggers
    store_full_text=True,
    store_url=True,
    client=GuardianClient(),
)


def next_cursor(records: list[ArticleRecord]) -> str | None:
    """The new cursor value after a successful pull: the date of the newest
    `updated_at` (falling back to `published_at`), so the next pull re-fetches
    anything touched the same day. Guardian `from-date` is date-granular."""
    stamps = [r.updated_at or r.published_at for r in records if r.updated_at or r.published_at]
    if not stamps:
        return None
    newest = max(stamps)
    day = newest.date() if newest.tzinfo else newest
    if isinstance(day, datetime):
        day = day.date()
    return day.isoformat()
