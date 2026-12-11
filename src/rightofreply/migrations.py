"""Schema migrations — minimal versioned-SQL runner.

No alembic at MVP: migrations are numbered SQL files applied in order inside
one transaction each, with an applied-versions table for idempotence. Same
invariant as the pipeline (ticket 09): re-running is always safe.
"""

from __future__ import annotations

from pathlib import Path

from rightofreply.db import connect

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def applied_versions(conn) -> set[int]:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
    return {r["version"] for r in rows}


def run_migrations(conn, migrations_dir: Path = MIGRATIONS_DIR) -> list[int]:
    """Apply every not-yet-applied migration in version order; return versions
    applied this run (empty list when the schema is current)."""
    versions = applied_versions(conn)
    files = sorted(migrations_dir.glob("*.sql"))
    applied_now: list[int] = []
    for path in files:
        version = int(path.stem.split("-", 1)[0])
        if version in versions:
            continue
        conn.execute(path.read_text())
        conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (version,))
        applied_now.append(version)
    return applied_now
