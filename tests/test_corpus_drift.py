"""Tests for the committed-corpus drift guard (ticket 12).

The committed corpus under data/synthetic-corpus must be byte-identical to
what the generator produces. Any hand-edit without regenerating fails CI.
"""

import json
from pathlib import Path

from corpus.generator import corpus_to_json, generate_corpus

COMMITTED = Path(__file__).parents[1] / "data" / "synthetic-corpus"


class TestDriftGuard:
    def test_committed_corpus_matches_generator_output(self) -> None:
        committed_files = sorted(COMMITTED.glob("*.json"))
        assert committed_files, "committed corpus missing — run the generator"

        generated = {
            f.name: corpus_to_json(generate_corpus(seed=42), slice_name=f.stem)
            for f in committed_files
        }
        for fname, expected_json in generated.items():
            committed = (COMMITTED / fname).read_text()
            assert committed == expected_json, (
                f"{fname} is stale — regenerate (python -m corpus.generator)"
            )

    def test_corpus_files_carry_the_hygiene_header(self) -> None:
        for f in COMMITTED.glob("*.json"):
            data = json.loads(f.read_text())
            assert data["header"]["synthetic"] is True
            assert "generator" in data["header"]
