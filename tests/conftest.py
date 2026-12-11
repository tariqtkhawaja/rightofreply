"""Shared test fixtures: one client factory, one token constant, monkeypatched
env (no leakage across tests).
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

OPERATOR_TOKEN = "test-token-1234"  # noqa: S105 - synthetic fixture, not a secret


@pytest.fixture(autouse=True)
def operator_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RIGHTOFREPLY_OPERATOR_TOKEN", OPERATOR_TOKEN)
    monkeypatch.delenv("RIGHTOFREPLY_RATE_LIMIT_DEFAULT", raising=False)
    monkeypatch.delenv("RIGHTOFREPLY_RATE_LIMIT_LLM", raising=False)


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {OPERATOR_TOKEN}"}


@pytest.fixture
def client() -> TestClient:
    from rightofreply.app import create_app

    return TestClient(create_app())
