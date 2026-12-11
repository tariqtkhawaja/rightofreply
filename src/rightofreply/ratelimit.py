"""Rate limiting (ticket 03): in-app, per-route, bearer-token-keyed token
bucket. In-memory counters — bounds metered LLM spend, not DDoS; limits
come from env config, never hardcoded.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class RateLimit:
    """A limit class: capacity and refill. Named because it appears in config."""

    name: str
    per_minute: int

    @property
    def per_second(self) -> float:
        return self.per_minute / 60.0


@dataclass
class TokenBucket:
    capacity: int
    refill_rate_per_sec: float
    _tokens: float = 0.0
    _updated: float = 0.0

    def __post_init__(self) -> None:
        self._tokens = float(self.capacity)
        self._updated = time.monotonic()

    def try_consume(self) -> bool:
        now = time.monotonic()
        self._tokens = min(
            float(self.capacity), self._tokens + (now - self._updated) * self.refill_rate_per_sec
        )
        self._updated = now
        if self._tokens >= 1:
            self._tokens -= 1
            return True
        return False


class BucketStore:
    """One bucket per (route, token, limit) — per-route per ticket 03."""

    def __init__(self) -> None:
        self._buckets: dict[tuple[str, str, RateLimit], TokenBucket] = {}

    def bucket_for(self, route: str, token_key: str, limit: RateLimit) -> TokenBucket:
        slot = (route, token_key, limit)
        if slot not in self._buckets:
            self._buckets[slot] = TokenBucket(
                capacity=limit.per_minute, refill_rate_per_sec=limit.per_second
            )
        return self._buckets[slot]


def _limit_for_route(path: str) -> RateLimit:
    """LLM-touching routes get the tight cap (ticket 03); declared here so the
    split exists before the pipeline routes arrive."""
    llm_routes: frozenset[str] = frozenset()
    llm_per_min = int(os.environ.get("RIGHTOFREPLY_RATE_LIMIT_LLM", "10"))
    if path in llm_routes:
        return RateLimit(name="llm", per_minute=llm_per_min)
    default_per_min = int(os.environ.get("RIGHTOFREPLY_RATE_LIMIT_DEFAULT", "60"))
    return RateLimit(name="default", per_minute=default_per_min)
