"""Tests for the shared error shape across the API surface.

Ticket 03's vocabulary: 401/403/422/429 all speak one error language.
(429's shape is exercised in the rate-limit tests.)
"""

from fastapi.testclient import TestClient

from rightofreply.app import create_app

TOKEN = "test-token-1234"  # noqa: S105 - synthetic test fixture, not a secret


def client() -> TestClient:
    import os

    os.environ["RIGHTOFREPLY_OPERATOR_TOKEN"] = TOKEN
    return TestClient(create_app())


def auth_header() -> dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN}"}


class TestErrorShape:
    def test_401_uses_shared_shape(self) -> None:
        response = client().get("/whoami")
        assert response.status_code == 401
        body = response.json()
        assert set(body.keys()) == {"error"}
        assert set(body["error"].keys()) == {"code", "message"}

    def test_422_uses_shared_shape(self) -> None:
        # No 422-producing route exists yet — placeholder replaced when the
        # first route with a request body lands. Skipped, not fake-passing.
        import pytest

        pytest.skip("first request-body route lands with the pipeline routes")
