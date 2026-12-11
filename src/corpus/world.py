"""The synthetic world registry (ticket 12): every entity in the corpus is
drawn from here — generation fails on anything outside it, so no real name
can enter by construction. Denylist strings are checked mechanically in CI.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class WorldEntity:
    name: str
    kind: str  # org | outlet | person | place | campaign


@dataclass(frozen=True)
class SyntheticWorld:
    org_name: str
    org_aliases: tuple[str, ...]
    cause_terms: tuple[str, ...]
    outlets: tuple[WorldEntity, ...]
    people: tuple[WorldEntity, ...]
    places: tuple[WorldEntity, ...]
    campaigns: tuple[WorldEntity, ...]
    # Strings that must never appear in generated output. Extend as real
    # counterparties become known; CI scans every generated document.
    denylist: tuple[str, ...] = field(default_factory=tuple)

    def all_entities(self) -> list[str]:
        entities = [self.org_name, *self.org_aliases]
        for group in (self.outlets, self.people, self.places, self.campaigns):
            entities.extend(e.name for e in group)
        return entities


SYNTHETIC_WORLD = SyntheticWorld(
    org_name="Fairfield Civic Trust",
    org_aliases=("FCT", "Fairfield Trust"),
    cause_terms=("housing", "planning", "local democracy"),
    outlets=(
        WorldEntity("The Meridian Courier", "outlet"),
        WorldEntity("Eastvale Observer", "outlet"),
    ),
    people=(
        WorldEntity("Amara Okafor", "person"),
        WorldEntity("Brendan Hale", "person"),
    ),
    places=(
        WorldEntity("Fairfield", "place"),
        WorldEntity("Netherbrook", "place"),
    ),
    campaigns=(
        WorldEntity("Safer Netherbrook Streets", "campaign"),
        WorldEntity("Fairfield Homes Now", "campaign"),
    ),
    denylist=(
        "NewsCord",  # companion product, never in corpus content
    ),
)
