"""Shared test fixtures: one client factory, one token constant, monkeypatched
env (no leakage across tests).
"""

from __future__ import annotations

import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from rightofreply.sources.base import ArticleRecord

OPERATOR_TOKEN = "test-token-1234"  # noqa: S105 - synthetic fixture, not a secret

# CI (ticket 02) always provides the pgvector service container; locally the
# storage tests skip when no Postgres is reachable.
TEST_PG_HOST_ENV = "RIGHTOFREPLY_TEST_PG_HOST"
TEST_DB = "rightofreply_test"


def _test_database_url() -> str:
    host = os.environ.get(TEST_PG_HOST_ENV, "localhost")
    return f"postgresql://postgres:postgres@{host}:5432/{TEST_DB}"


@pytest.fixture(scope="session")
def database() -> str:
    """A real Postgres with migrations applied, truncated per test. Skips the
    test when Postgres is unreachable (local runs without a container)."""
    url = _test_database_url()
    host = os.environ.get(TEST_PG_HOST_ENV, "localhost")
    try:
        # Connect to the default DB to create the test database, then apply
        # migrations through the app's own runner.
        server_url = f"postgresql://postgres:postgres@{host}:5432/postgres"
        with psycopg.connect(server_url, autocommit=True) as conn:
            exists = conn.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DB,)
            ).fetchone()
            if not exists:
                conn.execute(f'CREATE DATABASE "{TEST_DB}"')
    except psycopg.OperationalError as exc:
        pytest.skip(f"Postgres not reachable: {exc}")

    os.environ["RIGHTOFREPLY_DATABASE_URL"] = url
    from rightofreply.db import connect
    from rightofreply.migrations import run_migrations

    with connect() as conn:
        run_migrations(conn)
    return url


@pytest.fixture
def clean_db(database: str) -> str:
    """Truncate pipeline tables so each test starts from empty state."""
    from rightofreply.db import connect

    with connect() as conn:
        # CASCADE: chunks/embeddings reference articles and truncate with it.
        conn.execute("TRUNCATE articles, ingestion_cursors, chunks, embeddings CASCADE")
    return database


@pytest.fixture(autouse=True)
def operator_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RIGHTOFREPLY_OPERATOR_TOKEN", OPERATOR_TOKEN)
    monkeypatch.delenv("RIGHTOFREPLY_RATE_LIMIT_DEFAULT", raising=False)
    monkeypatch.delenv("RIGHTOFREPLY_RATE_LIMIT_LLM", raising=False)
    # NOTE: RIGHTOFREPLY_DATABASE_URL is owned by the session-scoped `database`
    # fixture (set once, when a DB-dependent test first needs it) — deliberately
    # not touched here, or per-test cleanup would break every later DB test.


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {OPERATOR_TOKEN}"}


@pytest.fixture
def client() -> TestClient:
    from rightofreply.app import create_app

    return TestClient(create_app())


# --- Guardian client fake --------------------------------------------------


class FakeClient:
    """Fake SourceClient returning canned records; optional failure."""

    def __init__(self, records: list[ArticleRecord], fail: bool = False) -> None:
        self.records = records
        self.fail = fail
        self.calls: list[str | None] = []

    def fetch_since(self, cursor: str | None) -> list[ArticleRecord]:
        self.calls.append(cursor)
        if self.fail:
            from rightofreply.sources.base import SourceFetchError

            raise SourceFetchError("boom")
        return self.records


@pytest.fixture
def fake_guardian(monkeypatch: pytest.MonkeyPatch) -> FakeClient:
    """Point the Guardian client at a FakeClient. Class-level patch: Source is
    a frozen dataclass, so patch the client's method, never the source's
    field. Returns the FakeClient the test can configure."""
    from rightofreply.sources import guardian as guardian_mod

    holder = FakeClient([])

    def _fetch_since(self: object, cursor: str | None) -> list[ArticleRecord]:
        return holder.fetch_since(cursor)

    monkeypatch.setattr(guardian_mod.GuardianClient, "fetch_since", _fetch_since)
    return holder
