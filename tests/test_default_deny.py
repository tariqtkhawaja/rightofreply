"""Tests for the API skeleton's default-deny boundary.

Seam: the HTTP surface. Every route is authenticated except /health;
every failure speaks the shared error shape.
"""

from fastapi.testclient import TestClient

from rightofreply.app import create_app


class TestDefaultDeny:
    def test_health_is_public(self) -> None:
        client = TestClient(create_app())
        response = client.get("/health")
        assert response.status_code == 200

    def test_unknown_route_rejected_with_shared_error_shape(self) -> None:
        client = TestClient(create_app())
        response = client.get("/nonexistent")
        assert response.status_code == 401
        assert response.json() == {
            "error": {"code": "unauthorized", "message": "Authentication required."}
        }

    def test_missing_bearer_token_is_401(self) -> None:
        client = TestClient(create_app())
        response = client.get("/whoami")
        assert response.status_code == 401
        body = response.json()
        assert body["error"]["code"] == "unauthorized"

    def test_wrong_bearer_token_is_401(self) -> None:
        client = TestClient(create_app())
        response = client.get("/whoami", headers={"Authorization": "Bearer wrong-token"})
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthorized"

    def test_malformed_authorization_header_is_401(self) -> None:
        client = TestClient(create_app())
        response = client.get("/whoami", headers={"Authorization": "Basic abc"})
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthorized"
