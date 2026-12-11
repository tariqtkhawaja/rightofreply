"""HTTP-surface behaviour: default-deny boundary, /whoami, /echo, rate limits.

Seam: the HTTP surface. Auth, strict validation, the shared error shape, and
bearer-token-keyed rate limiting all exercise through real routes.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from rightofreply.app import create_app


class TestDefaultDeny:
    def test_health_is_public(self, client: TestClient) -> None:
        assert client.get("/health").status_code == 200

    def test_unknown_route_rejected_with_shared_error_shape(self, client: TestClient) -> None:
        response = client.get("/nonexistent")
        assert response.status_code == 401
        assert response.json() == {
            "error": {"code": "unauthorized", "message": "Authentication required."}
        }

    def test_missing_bearer_token_is_401(self, client: TestClient) -> None:
        response = client.get("/whoami")
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthorized"

    def test_wrong_bearer_token_is_401(self, client: TestClient) -> None:
        response = client.get("/whoami", headers={"Authorization": "Bearer wrong"})
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthorized"

    def test_malformed_authorization_header_is_401(self, client: TestClient) -> None:
        response = client.get("/whoami", headers={"Authorization": "Basic abc"})
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthorized"


class TestWhoami:
    def test_returns_resolved_principal(self, client: TestClient, auth_headers: dict) -> None:
        response = client.get("/whoami", headers=auth_headers)
        assert response.status_code == 200
        assert response.json() == {"operator": "operator"}

    def test_response_is_schema_pinned(self, client: TestClient, auth_headers: dict) -> None:
        response = client.get("/whoami", headers=auth_headers)
        assert set(response.json().keys()) == {"operator"}


class TestStrictValidation:
    def test_valid_body_is_accepted(self, client: TestClient, auth_headers: dict) -> None:
        response = client.post("/echo", json={"text": "hello"}, headers=auth_headers)
        assert response.status_code == 200
        assert response.json() == {"text": "hello"}

    def test_unknown_field_rejected_with_shared_shape(
        self, client: TestClient, auth_headers: dict
    ) -> None:
        response = client.post("/echo", json={"text": "hi", "extra": 1}, headers=auth_headers)
        assert response.status_code == 422
        body = response.json()
        assert set(body.keys()) == {"error"}
        assert body["error"]["code"] == "validation_error"

    def test_oversized_field_rejected(self, client: TestClient, auth_headers: dict) -> None:
        response = client.post("/echo", json={"text": "x" * 10_001}, headers=auth_headers)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"

    def test_unauthenticated_body_rejected_first(self, client: TestClient) -> None:
        response = client.post("/echo", json={"text": "hello"})
        assert response.status_code == 401


class TestRateLimitHTTP:
    def test_exhausted_limit_is_429_with_shared_shape(
        self, auth_headers: dict, monkeypatch
    ) -> None:
        monkeypatch.setenv("RIGHTOFREPLY_RATE_LIMIT_DEFAULT", "3")
        client = TestClient(create_app())
        for _ in range(3):
            assert client.get("/whoami", headers=auth_headers).status_code == 200
        response = client.get("/whoami", headers=auth_headers)
        assert response.status_code == 429
        body = response.json()
        assert set(body.keys()) == {"error"}
        assert body["error"]["code"] == "rate_limited"

    def test_limit_is_per_route_per_token(self, auth_headers: dict, monkeypatch) -> None:
        monkeypatch.setenv("RIGHTOFREPLY_RATE_LIMIT_DEFAULT", "1")
        client = TestClient(create_app())
        assert client.get("/whoami", headers=auth_headers).status_code == 200
        # Different route, same token: independent bucket.
        assert client.post("/echo", json={"text": "hi"}, headers=auth_headers).status_code == 200
        # /health is never limited.
        assert client.get("/health").status_code == 200


def test_llm_routes_have_independent_limits(monkeypatch, auth_headers) -> None:
    from rightofreply import app
    from rightofreply.embedder import EmbeddingError

    def unavailable():
        raise EmbeddingError("offline")

    monkeypatch.setenv("RIGHTOFREPLY_RATE_LIMIT_LLM", "2")
    client = TestClient(create_app())
    for stage in ("embed", "classify", "draft"):
        monkeypatch.setattr(app, f"run_{stage}_pending", unavailable)
        route = f"/{stage}/pending"
        for _ in range(2):
            response = client.post(route, headers=auth_headers)
            assert response.status_code == 500
            assert response.json()["error"]["code"] == "embedding_unavailable"
        response = client.post(route, headers=auth_headers)
        assert response.status_code == 429
        assert response.json()["error"]["code"] == "rate_limited"
    for _ in range(3):
        assert client.get("/whoami", headers=auth_headers).status_code == 200
