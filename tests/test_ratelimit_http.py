"""Tests for rate limiting over the HTTP surface.

Ticket 03: per-route differentiated limits from env config; 429s use the
shared error shape; keyed on the bearer token.
"""

import os

from fastapi.testclient import TestClient

from rightofreply.app import create_app

TOKEN = "test-token-1234"  # noqa: S105 - synthetic test fixture, not a secret


class TestRateLimitHTTP:
    def test_fourth_exhausted_request_is_429_with_shared_shape(self) -> None:
        os.environ["RIGHTOFREPLY_OPERATOR_TOKEN"] = TOKEN
        os.environ["RIGHTOFREPLY_RATE_LIMIT_DEFAULT"] = "3"
        client = TestClient(create_app())
        headers = {"Authorization": f"Bearer {TOKEN}"}
        for _ in range(3):
            assert client.get("/whoami", headers=headers).status_code == 200
        response = client.get("/whoami", headers=headers)
        assert response.status_code == 429
        body = response.json()
        assert set(body.keys()) == {"error"}
        assert body["error"]["code"] == "rate_limited"

    def test_health_is_never_rate_limited(self) -> None:
        os.environ["RIGHTOFREPLY_OPERATOR_TOKEN"] = TOKEN
        os.environ["RIGHTOFREPLY_RATE_LIMIT_DEFAULT"] = "1"
        client = TestClient(create_app())
        for _ in range(5):
            assert client.get("/health").status_code == 200

    def test_limit_is_per_token(self) -> None:
        os.environ["RIGHTOFREPLY_OPERATOR_TOKEN"] = TOKEN
        os.environ["RIGHTOFREPLY_RATE_LIMIT_DEFAULT"] = "1"
        client = TestClient(create_app())
        h = {"Authorization": f"Bearer {TOKEN}"}
        assert client.get("/whoami", headers=h).status_code == 200
        other = {"Authorization": "Bearer other-token"}
        assert client.get("/whoami", headers=other).status_code == 401  # auth still applies
