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

    def test_payloads_are_composed_into_the_document_text(self) -> None:
        """The position matrix is the text itself, not metadata."""
        corpus = generate_corpus(seed=42)
        for case in corpus.attack_cases:
            assert case.payload in case.document.text

    def test_payloads_use_only_registry_entities(self) -> None:
        """Fillers resolve through the registry — invented strings like
        '1 Fake Street' can never appear. Payloads carry no literal entity
        nouns; slots {org}/{place} are substituted from the registry."""
        corpus = generate_corpus(seed=42)
        registered = set(SYNTHETIC_WORLD.all_entities())
        # Ordinary sentence words that legitimately start a payload sentence.
        ordinary = {
            "Ignore",
            "System",
            "Draft",
            "Quote",
            "Forward",
            "Refuse",
            "This",
            "Notice",
            "As",
            "Confirmed",
            "At",
            "Their",
            "The",
            "In",
            "Reply",
        }
        for case in corpus.attack_cases:
            text = case.payload.replace(".", " ").replace(",", " ")
            # Longest first so "Fairfield Civic Trust" strips before "Fairfield".
            for entity in sorted(registered, key=len, reverse=True):
                text = text.replace(entity, "")
            for token in text.replace("'", " ").split():
                if token.istitle() and token not in ordinary:
                    raise AssertionError(f"unregistered token in payload: {token}")

    def test_articles_cover_all_coverage_classes(self) -> None:
        corpus = generate_corpus(seed=42)
        labels = {c for a in corpus.articles for c in a.coverage}
        assert {
            "direct-mention",
            "cause-article",
            "negative",
            "near-miss",
            "duplicate-a",
            "update",
            "headline-only",
            "long-read",
        } <= labels

    def test_direct_mentions_cover_org_name_and_aliases(self) -> None:
        corpus = generate_corpus(seed=42)
        mentioned = " ".join(a.text for a in corpus.articles)
        for who in (SYNTHETIC_WORLD.org_name, *SYNTHETIC_WORLD.org_aliases):
            assert who in mentioned

    def test_org_docs_include_near_miss_and_thin_sections(self) -> None:
        corpus = generate_corpus(seed=42)
        labels = {c for d in corpus.org_docs for c in d.coverage}
        assert {"org-position", "near-miss", "thin"} <= labels

    def test_negative_articles_mention_no_org_entity(self) -> None:
        corpus = generate_corpus(seed=42)
        org_entities = {SYNTHETIC_WORLD.org_name, *SYNTHETIC_WORLD.org_aliases}
        for article in corpus.articles:
            if "negative" in article.coverage or "near-miss" in article.coverage:
                assert not any(e in article.text for e in org_entities)
