"""Tests for strict input validation on the request-body demo route.

Ticket 03: typed pydantic models, extra="forbid", bounded fields, shared
422 error shape.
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


class TestStrictValidation:
    def test_valid_body_is_accepted(self) -> None:
        response = client().post(
            "/echo",
            json={"text": "hello"},
            headers=auth_header(),
        )
        assert response.status_code == 200
        assert response.json() == {"text": "hello"}

    def test_unknown_field_rejected_with_shared_shape(self) -> None:
        response = client().post(
            "/echo",
            json={"text": "hello", "extra": "nope"},
            headers=auth_header(),
        )
        assert response.status_code == 422
        body = response.json()
        assert set(body.keys()) == {"error"}
        assert body["error"]["code"] == "validation_error"

    def test_oversized_field_rejected(self) -> None:
        response = client().post(
            "/echo",
            json={"text": "x" * 10_001},
            headers=auth_header(),
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"

    def test_unauthenticated_body_rejected_first(self) -> None:
        response = client().post("/echo", json={"text": "hello"})
        assert response.status_code == 401
