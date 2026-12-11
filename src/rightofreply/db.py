"""Database access (ticket 09): psycopg 3, one connection per operation.

Postgres is the pipeline spine — the `articles` table is the single source of
pipeline state. Config from env; never hardcoded. The connection helper is the
one place that knows how to reach Postgres, so tests and stage runners share
one vocabulary.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import psycopg
from psycopg import Connection
from psycopg.rows import dict_row

DATABASE_URL_ENV = "RIGHTOFREPLY_DATABASE_URL"


class DatabaseConfigError(RuntimeError):
    """Raised when no database URL is configured — loud, per ticket 09's
    failure invariant: state says what happened."""


def database_url() -> str:
    url = os.environ.get(DATABASE_URL_ENV, "").strip()
    if not url:
        raise DatabaseConfigError(
            f"{DATABASE_URL_ENV} is not set; the pipeline spine needs Postgres."
        )
    return url


@contextmanager
def connect() -> Iterator[Connection[dict[str, Any]]]:
    """One connection, one transaction, committed on success / rolled back on
    exception. Re-running any stage is always safe — this helper guarantees the
    transactional half of that invariant."""
    with psycopg.connect(database_url(), row_factory=dict_row) as conn:
        with conn.transaction():
            yield conn


def fetch_all(query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def execute_statement(query: str, params: tuple[Any, ...] = ()) -> int:
    """Run a statement that returns no rows (UPDATE/DELETE/DDL); return the
    row count. Distinct from fetch_all because psycopg refuses .fetchall()
    on rowless commands."""
    with connect() as conn:
        cursor = conn.execute(query, params)
        count = cursor.rowcount
    return count
