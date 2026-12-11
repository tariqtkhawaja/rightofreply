"""HTTP-surface tests for the pipeline routes (ticket 09's vocabulary).

Storage-independent cases (auth, unknown source, bad status filter) run
without Postgres; the happy paths use the real-Postgres fixture.
"""

from __future__ import annotations

import pytest

from tests.test_ingest_store import FakeClient, make_record  # noqa: F401


def test_ingest_run_requires_auth(client) -> None:
    response = client.post("/ingest/run", json={"source_id": "guardian"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_articles_requires_auth(client) -> None:
    response = client.get("/articles")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_ingest_run_unknown_source_is_shared_shape(client, auth_headers) -> None:
    response = client.post("/ingest/run", json={"source_id": "nope"}, headers=auth_headers)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unknown_source"


def test_ingest_run_rejects_extra_fields(client, auth_headers) -> None:
    response = client.post(
        "/ingest/run",
        json={"source_id": "guardian", "extra": "nope"},
        headers=auth_headers,
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_articles_rejects_unknown_status(client, auth_headers) -> None:
    response = client.get("/articles", params={"status": "bogus"}, headers=auth_headers)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unknown_status"


def test_articles_empty_list(client, auth_headers, monkeypatch) -> None:
    # No DB configured → honest 500 in the shared shape (ticket 09: failures
    # say what happened; the route never fabricates an empty success).
    response = client.get("/articles", headers=auth_headers)
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "storage_unavailable"


@pytest.mark.usefixtures("clean_db")
def test_ingest_then_articles_end_to_end(client, auth_headers) -> None:
    # Seed a successful pull by faking the Guardian client at the source seam.
    from rightofreply import ingest as ingest_mod
    from rightofreply.sources import guardian as guardian_mod

    records = [make_record(url="https://example.test/a"), make_record(url="https://example.test/b")]

    class _Wrapper:
        def fetch_since(self, cursor: str | None) -> list:
            return records

    monkey_target = guardian_mod.GuardianClient
    original = monkey_target.fetch_since
    monkey_target.fetch_since = _Wrapper.fetch_since  # type: ignore[method-assign]
    try:
        # ensure the registered source uses a fresh client instance
        ingest_mod.SOURCES["guardian"] = guardian_mod.GUARDIAN_SOURCE.__class__(
            source_id=guardian_mod.GUARDIAN_SOURCE.source_id,
            kind=guardian_mod.GUARDIAN_SOURCE.kind,
            terms_tier=guardian_mod.GUARDIAN_SOURCE.terms_tier,
            attribution=guardian_mod.GUARDIAN_SOURCE.attribution,
            cadence=guardian_mod.GUARDIAN_SOURCE.cadence,
            store_full_text=guardian_mod.GUARDIAN_SOURCE.store_full_text,
            store_url=guardian_mod.GUARDIAN_SOURCE.store_url,
            client=guardian_mod.GuardianClient(),
        )
        response = client.post("/ingest/run", json={"source_id": "guardian"}, headers=auth_headers)
    finally:
        monkey_target.fetch_since = original  # type: ignore[method-assign]

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["inserted"] == 2

    listing = client.get("/articles", headers=auth_headers)
    assert listing.status_code == 200
    payload = listing.json()
    assert payload["total"] == 2
    assert {a["url"] for a in payload["articles"]} == {
        "https://example.test/a",
        "https://example.test/b",
    }
    assert all(a["status"] == "stored" for a in payload["articles"])
