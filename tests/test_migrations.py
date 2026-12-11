"""Migration-runner unit tests — storage-independent (no Postgres needed).

CI caught the first version of this: the runner parsed `NN-slug.sql` but the
files are `NN_slug.sql`. Version extraction now takes leading digits whatever
the separator, and a file with no version is a loud packaging error.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from rightofreply.migrations import _version_of


def test_version_of_underscore_separator(tmp_path: Path) -> None:
    assert _version_of(tmp_path / "001_articles_spine.sql") == 1


def test_version_of_dash_separator(tmp_path: Path) -> None:
    assert _version_of(tmp_path / "002-embeddings.sql") == 2


def test_version_of_multi_digit(tmp_path: Path) -> None:
    assert _version_of(tmp_path / "010_flags.sql") == 10


def test_version_of_missing_prefix_is_loud(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no numeric version prefix"):
        _version_of(tmp_path / "articles_spine.sql")


def test_committed_migrations_all_have_versions() -> None:
    from rightofreply.migrations import MIGRATIONS_DIR

    files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    assert files, "no migration files found — packaging error"
    for path in files:
        _version_of(path)  # raises on a bad name
