"""Tests for the /whoami route — the one authenticated demo route.

Proves auth, response_model pinning, and the resolved principal flow over
the HTTP surface.
"""

from fastapi.testclient import TestClient

from rightofreply.app import create_app

OPERATOR_TOKEN = "test-token-1234"  # noqa: S105 - synthetic test fixture, not a secret


def authed_client() -> TestClient:
    import os

    os.environ["RIGHTOFREPLY_OPERATOR_TOKEN"] = OPERATOR_TOKEN
    return TestClient(create_app())


class TestWhoami:
    def test_returns_resolved_principal(self) -> None:
        client = authed_client()
        response = client.get("/whoami", headers={"Authorization": f"Bearer {OPERATOR_TOKEN}"})
        assert response.status_code == 200
        assert response.json() == {"operator": "operator"}

    def test_response_has_no_extra_fields(self) -> None:
        client = authed_client()
        response = client.get("/whoami", headers={"Authorization": f"Bearer {OPERATOR_TOKEN}"})
        assert set(response.json().keys()) == {"operator"}
