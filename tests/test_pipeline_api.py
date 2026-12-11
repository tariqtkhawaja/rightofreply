"""HTTP-surface tests for the pipeline routes (ticket 09's vocabulary).

Storage-independent cases (auth, unknown source, bad status filter) run
without Postgres; the happy paths use the real-Postgres fixture.
"""

from __future__ import annotations

import pytest

from tests.test_ingest_store import make_record


def test_ingest_run_requires_auth(client) -> None:
    response = client.post("/ingest/run", json={"source_id": "guardian"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_articles_requires_auth(client) -> None:
    response = client.get("/articles")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_embed_pending_requires_auth(client) -> None:
    response = client.post("/embed/pending")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_classify_pending_requires_auth(client) -> None:
    response = client.post("/classify/pending")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_flags_requires_auth(client) -> None:
    response = client.get("/flags")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_flags_rejects_unknown_review_state(client, auth_headers) -> None:
    response = client.get("/flags", params={"review_state": "bogus"}, headers=auth_headers)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unknown_review_state"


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


@pytest.mark.usefixtures("clean_db")
def test_embed_pending_end_to_end(
    client, auth_headers, fake_guardian, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Ingest then embed through the API surface, with the embedder faked so no
    # key is needed; the cosine assertions live in test_chunk_embed.py.
    from rightofreply import app as app_module
    from rightofreply.embed_pipeline import run_embed_pending as real_run
    from tests.test_chunk_embed import DeterministicEmbedder

    fake_guardian.records = [make_record(url="https://example.test/a")]
    assert (
        client.post("/ingest/run", json={"source_id": "guardian"}, headers=auth_headers).status_code
        == 200
    )

    # app.py imported the runner by name, so patch its module global.
    monkeypatch.setattr(
        app_module,
        "run_embed_pending",
        lambda: real_run(DeterministicEmbedder()),  # type: ignore[arg-type]
    )

    response = client.post("/embed/pending", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["articles_chunked"] == 1
    assert body["chunks_created"] >= 1
    assert body["embedded"] == body["chunks_created"]

    listing = client.get("/articles", params={"status": "embedded"}, headers=auth_headers)
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    # Idempotent re-run: nothing new chunked or embedded.
    rerun = client.post("/embed/pending", headers=auth_headers)
    assert rerun.status_code == 200
    assert rerun.json()["articles_chunked"] == 0


@pytest.mark.usefixtures("clean_db")
def test_classify_then_flags_end_to_end(
    client, auth_headers, fake_guardian, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Ingest → embed → classify through the API surface, embedder and
    # classifier both faked; the gate/rollback assertions live in
    # test_classify_flag.py.
    from rightofreply import app as app_module
    from rightofreply.embed_pipeline import run_embed_pending as real_embed
    from tests.test_chunk_embed import DeterministicEmbedder

    fake_guardian.records = [
        make_record(
            url="https://example.test/mention",
            headline="Fairfield Civic Trust demands answers",
        )
    ]
    assert (
        client.post("/ingest/run", json={"source_id": "guardian"}, headers=auth_headers).status_code
        == 200
    )
    monkeypatch.setattr(
        app_module,
        "run_embed_pending",
        lambda: real_embed(DeterministicEmbedder()),  # type: ignore[arg-type]
    )
    assert client.post("/embed/pending", headers=auth_headers).status_code == 200

    # No classifier key configured: the direct-mention headline still flags —
    # Tier 1 is deterministic and needs no LLM.
    response = client.post("/classify/pending", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["articles_classified"] == 1
    assert body["flags_raised"] == 1
    assert body["cleared"] == 0

    listing = client.get("/articles", params={"status": "flagged"}, headers=auth_headers)
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    flags = client.get("/flags", headers=auth_headers)
    assert flags.status_code == 200
    payload = flags.json()
    assert payload["total"] == 1
    flag = payload["flags"][0]
    assert flag["tier"] == "direct-mention"
    assert flag["quote_verified"] is True
    assert flag["review_state"] == "raised"

    # Idempotent re-run: nothing new classified or raised.
    rerun = client.post("/classify/pending", headers=auth_headers)
    assert rerun.status_code == 200
    assert rerun.json()["articles_classified"] == 0


@pytest.mark.usefixtures("clean_db")
def test_classify_endpoint_failure_is_shared_shape_500(
    client, auth_headers, fake_guardian, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A Tier-2 misconfiguration is a server problem: shared error shape, honest
    # 500, article stays `embedded` (rollback verified in test_classify_flag.py).
    from rightofreply import app as app_module
    from rightofreply.embed_pipeline import run_embed_pending as real_embed
    from tests.test_chunk_embed import DeterministicEmbedder

    fake_guardian.records = [make_record(url="https://example.test/no-mention")]
    assert (
        client.post("/ingest/run", json={"source_id": "guardian"}, headers=auth_headers).status_code
        == 200
    )
    monkeypatch.setattr(
        app_module,
        "run_embed_pending",
        lambda: real_embed(DeterministicEmbedder()),  # type: ignore[arg-type]
    )
    assert client.post("/embed/pending", headers=auth_headers).status_code == 200
    # No CLASSIFIER_API_* env: run_classify_pending raises ClassifierError.

    response = client.post("/classify/pending", headers=auth_headers)
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "classification_unavailable"
