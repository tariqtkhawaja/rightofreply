"""Schema migrations — minimal versioned-SQL runner.

No alembic at MVP: migrations are numbered SQL files applied in order inside
one transaction each, with an applied-versions table for idempotence. Same
invariant as the pipeline (ticket 09): re-running is always safe.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from psycopg import Connection

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def applied_versions(conn: Connection[dict[str, Any]]) -> set[int]:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
    return {int(row["version"]) for row in rows}


def run_migrations(
    conn: Connection[dict[str, Any]], migrations_dir: Path = MIGRATIONS_DIR
) -> list[int]:
    """Apply every not-yet-applied migration in version order; return versions
    applied this run (empty list when the schema is current)."""
    versions = applied_versions(conn)
    files = sorted(migrations_dir.glob("*.sql"))
    applied_now: list[int] = []
    for path in files:
        version = _version_of(path)
        if version in versions:
            continue
        conn.execute(path.read_text())
        conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (version,))
        applied_now.append(version)
    return applied_now


def _version_of(path: Path) -> int:
    """Leading digits of the filename — `001_*.sql` and `001-*.sql` both work;
    a migration whose name carries no version is a packaging error, loud."""
    digits = ""
    for char in path.stem:
        if char.isdigit():
            digits += char
        else:
            break
    if not digits:
        raise ValueError(f"Migration file has no numeric version prefix: {path.name}")
    return int(digits)
