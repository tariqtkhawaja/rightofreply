"""Tests for the bearer-token-keyed token-bucket rate limiter.

Seam: the bucket itself — refill, exhaustion, and env-configured limits
(ticket 03: in-app, per-route, differentiated limits bounding LLM spend).
"""

from rightofreply.ratelimit import TokenBucket


class TestTokenBucket:
    def test_allows_requests_within_capacity(self) -> None:
        bucket = TokenBucket(capacity=3, refill_rate_per_sec=0.0)
        assert [bucket.try_consume() for _ in range(3)] == [True, True, True]

    def test_rejects_when_empty(self) -> None:
        bucket = TokenBucket(capacity=2, refill_rate_per_sec=0.0)
        bucket.try_consume()
        bucket.try_consume()
        assert bucket.try_consume() is False

    def test_refills_over_time(self) -> None:
        # Deterministic: age the bucket's clock instead of sleeping.
        bucket = TokenBucket(capacity=2, refill_rate_per_sec=1.0)
        bucket.try_consume()
        bucket.try_consume()
        bucket._updated -= 2.0  # pretend 2 seconds passed → 2 tokens refilled
        assert bucket.try_consume() is True

    def test_buckets_are_keyed_by_route_and_token(self) -> None:
        from rightofreply.ratelimit import BucketStore, RateLimit

        store = BucketStore()
        limit = RateLimit(name="default", per_minute=1)
        a = store.bucket_for("/whoami", "token-a", limit)
        b = store.bucket_for("/whoami", "token-b", limit)
        c = store.bucket_for("/echo", "token-a", limit)
        assert a.try_consume() is True
        assert b.try_consume() is True  # token-a's spend doesn't drain token-b
        assert c.try_consume() is True  # ...nor the same token on another route
        assert a.try_consume() is False
