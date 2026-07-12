"""P9.7 per-key rate limits (SEC-A5 follow-through) — enforce the `api_keys`
`rate_limit_rpm` / `daily_quota` / `max_concurrency` columns on the `/v1`
surface (they have existed since migration 0002 but were never enforced; the
P9.3 session note assigned enforcement here).

Counters live in Redis: fixed one-minute and one-day windows keyed by the UTC
clock (`INCR` + `EXPIRE`), and an in-flight gauge for concurrency with a
safety TTL so a crashed process can never leak permits forever. All three
limits are per **key**, not per workspace (the workspace-level concurrent-run
quota is P9.7 part A).

Enforcement **fails open**: rate limiting protects availability, so an
unreachable Redis logs a warning and lets the request through rather than
becoming the outage itself. A NULL column means unlimited.
"""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass

from redis.asyncio import Redis

__all__ = ["KeyLimits", "KeyRateLimiter", "RateLimited"]

logger = logging.getLogger("tamtree.ratelimit")

# The in-flight gauge would leak a permit if a process died mid-request; the
# TTL (refreshed on every acquire) bounds that leak. Must comfortably exceed
# the longest legitimate /v1 request (a run POST waiting its sync window).
_CONCURRENCY_TTL_S = 600


@dataclass(frozen=True)
class KeyLimits:
    """One key's limit columns plus a stable ref for its counter keys."""

    key_ref: str  # "{workspace_id}:{prefix}" — stable across restarts
    rate_limit_rpm: int | None = None
    daily_quota: int | None = None
    max_concurrency: int | None = None

    def enforced(self) -> bool:
        return any(
            limit is not None
            for limit in (self.rate_limit_rpm, self.daily_quota, self.max_concurrency)
        )


class RateLimited(Exception):
    """A limit was exceeded; the caller maps this to HTTP 429."""

    def __init__(self, code: str, message: str, retry_after_s: int | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retry_after_s = retry_after_s


class KeyRateLimiter:
    def __init__(self, redis: Redis, *, clock: Callable[[], float] = time.time) -> None:
        self._redis = redis
        self._clock = clock

    async def acquire(self, limits: KeyLimits) -> bool:
        """Check every configured limit; count the request. Returns True when a
        concurrency permit was taken (the caller must `release` it after the
        response). Raises `RateLimited` on any exceeded limit; a Redis failure
        fails open."""
        now = self._clock()
        try:
            if limits.rate_limit_rpm is not None:
                minute = int(now // 60)
                count = await self._bump(f"rlk:{limits.key_ref}:m:{minute}", ttl_s=120)
                if count > limits.rate_limit_rpm:
                    raise RateLimited(
                        "rate_limited",
                        f"this API key is limited to {limits.rate_limit_rpm} requests"
                        " per minute — slow down and retry",
                        retry_after_s=max(1, 60 - int(now % 60)),
                    )
            if limits.daily_quota is not None:
                day = time.strftime("%Y%m%d", time.gmtime(now))
                count = await self._bump(f"rlk:{limits.key_ref}:d:{day}", ttl_s=90_000)
                if count > limits.daily_quota:
                    raise RateLimited(
                        "quota_exhausted",
                        f"this API key's daily quota of {limits.daily_quota} requests"
                        " is used up — it resets at midnight UTC",
                    )
            if limits.max_concurrency is not None:
                gauge = f"rlk:{limits.key_ref}:c"
                in_flight = int(await self._redis.incr(gauge))
                await self._redis.expire(gauge, _CONCURRENCY_TTL_S)
                if in_flight > limits.max_concurrency:
                    await self._redis.decr(gauge)
                    raise RateLimited(
                        "too_many_concurrent",
                        f"this API key allows {limits.max_concurrency} concurrent"
                        " request(s) — wait for one to finish",
                    )
                return True
        except RateLimited:
            raise
        except Exception:
            logger.warning("rate-limit check failed open (redis unavailable?)", exc_info=True)
        return False

    async def release(self, limits: KeyLimits) -> None:
        """Return a concurrency permit. Best-effort: the gauge's TTL is the
        backstop, and a post-expiry DECR is floored back to zero."""
        try:
            gauge = f"rlk:{limits.key_ref}:c"
            if int(await self._redis.decr(gauge)) < 0:
                await self._redis.delete(gauge)
        except Exception:
            logger.warning("rate-limit release failed (redis unavailable?)", exc_info=True)

    async def _bump(self, key: str, *, ttl_s: int) -> int:
        count = int(await self._redis.incr(key))
        if count == 1:  # first hit in this window owns the expiry
            await self._redis.expire(key, ttl_s)
        return count
