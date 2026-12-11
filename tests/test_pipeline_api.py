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


@pytest.mark.usefixtures("clean_db")
def test_articles_empty_list(client, auth_headers) -> None:
    response = client.get("/articles", headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == {"articles": [], "total": 0}


@pytest.mark.usefixtures("clean_db")
def test_ingest_then_articles_end_to_end(client, auth_headers, fake_guardian) -> None:
    fake_guardian.records = [
        make_record(url="https://example.test/a"),
        make_record(url="https://example.test/b"),
    ]
    response = client.post("/ingest/run", json={"source_id": "guardian"}, headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["inserted"] == 2
    assert body["cursor"] == "2026-12-01"

    listing = client.get("/articles", headers=auth_headers)
    assert listing.status_code == 200
    payload = listing.json()
    assert payload["total"] == 2
    assert {a["url"] for a in payload["articles"]} == {
        "https://example.test/a",
        "https://example.test/b",
    }
    assert all(a["status"] == "stored" for a in payload["articles"])
