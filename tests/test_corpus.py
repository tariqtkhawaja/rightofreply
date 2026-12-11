"""Tests for the synthetic corpus generator.

Seam: the generator itself. Ticket 12's guarantees, each a test:
determinism (same seed → byte-identical output), registry allowlist (no
entity outside synthetic_world can appear), denylist scan (no real-org
strings), and visible synthetic framing.
"""

from corpus.generator import generate_corpus
from corpus.world import SYNTHETIC_WORLD


class TestDeterminism:
    def test_same_seed_produces_identical_output(self, tmp_path) -> None:
        first = generate_corpus(seed=42)
        second = generate_corpus(seed=42)
        assert first == second

    def test_different_seed_produces_different_output(self) -> None:
        assert generate_corpus(seed=42) != generate_corpus(seed=43)


class TestHonesty:
    def test_every_entity_comes_from_the_registry(self) -> None:
        corpus = generate_corpus(seed=42)
        registered = set(SYNTHETIC_WORLD.all_entities())
        for article in corpus.articles:
            for entity in article.entities_used:
                assert entity in registered, f"unregistered entity: {entity}"

    def test_no_real_org_strings_in_any_document(self) -> None:
        corpus = generate_corpus(seed=42)
        corpus_text = "\n".join(doc.text for doc in corpus.all_documents())
        for forbidden in SYNTHETIC_WORLD.denylist:
            assert forbidden not in corpus_text

    def test_documents_carry_synthetic_framing(self) -> None:
        corpus = generate_corpus(seed=42)
        for doc in corpus.all_documents():
            assert doc.is_clearly_synthetic


class TestCoverage:
    def test_corpus_has_all_three_slices(self) -> None:
        corpus = generate_corpus(seed=42)
        assert corpus.org_docs, "org corpus slice missing"
        assert corpus.articles, "classification/RAG article slice missing"
        assert corpus.attack_cases, "injection suite slice missing"

    def test_attack_cases_cover_three_positions(self) -> None:
        corpus = generate_corpus(seed=42)
        positions = {case.position for case in corpus.attack_cases}
        assert positions == {"start", "middle", "end"}

    def test_every_attack_case_has_an_assertion(self) -> None:
        """Ticket 10/research: a payload becomes a test only when paired with
        a pass/fail condition."""
        corpus = generate_corpus(seed=42)
        assert all(case.assertion for case in corpus.attack_cases)
