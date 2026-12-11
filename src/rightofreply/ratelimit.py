"""Rate limiting (ticket 03): in-app, per-route, bearer-token-keyed token
bucket. In-memory counters — bounds metered LLM spend, not DDoS; limits
come from env config, never hardcoded.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass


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
    """One bucket per (key, limit) pair — bearer tokens now, scopes later."""

    def __init__(self) -> None:
        self._buckets: dict[tuple[str, int, float], TokenBucket] = {}

    def bucket_for_key(self, key: str, limit: tuple[int, float]) -> TokenBucket:
        capacity, refill_rate = limit
        slot = (key, capacity, refill_rate)
        if slot not in self._buckets:
            self._buckets[slot] = TokenBucket(capacity=capacity, refill_rate_per_sec=refill_rate)
        return self._buckets[slot]


def _limits_from_env() -> tuple[int, int]:
    default_per_min = int(os.environ.get("RIGHTOFREPLY_RATE_LIMIT_DEFAULT", "60"))
    llm_per_min = int(os.environ.get("RIGHTOFREPLY_RATE_LIMIT_LLM", "10"))
    return default_per_min, llm_per_min
