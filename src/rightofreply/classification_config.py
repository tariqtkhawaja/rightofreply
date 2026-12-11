"""Classification config (ticket 09's two tiers, config-declared).

The org identity and cause terms live here, in the `Source`-register spirit:
what counts as "concerns the organisation or its causes" is a config fact, not
code. Re-classification after a config change is a table operation (re-run the
stage) — nothing is baked into stored rows except the matched terms themselves.

The values are the synthetic org's (ticket 12) — Fairfield Civic Trust —
because the data-hygiene constraint forbids real entities in this repo. When a
real operator deploys this, they change this file's values, never its shape.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ClassificationConfig:
    """What the classifier looks for. Names/aliases drive Tier 1 (deterministic
    matching); cause terms drive Tier 2 (LLM verdict + supporting quote)."""

    org_name: str
    org_aliases: tuple[str, ...]
    cause_terms: tuple[str, ...]

    @property
    def mention_terms(self) -> tuple[str, ...]:
        """Every string whose presence is a Tier-1 direct mention."""
        return (self.org_name, *self.org_aliases)


CLASSIFICATION_CONFIG = ClassificationConfig(
    org_name="Fairfield Civic Trust",
    org_aliases=("FCT", "Fairfield Trust"),
    cause_terms=("housing", "planning", "local democracy"),
)
