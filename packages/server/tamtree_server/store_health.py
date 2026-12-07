"""knowledge-plugins B5: is a knowledge store reachable, and how has it been doing?

Two answers, reported together because they say different things:

- `breaker` — this process's circuit breaker for the store (B1): what recent
  searches found. Free to read, and `healthy` for a store nothing has called yet.
- `ok` — what the store says about itself *now*, from its own `health()` (the
  SDK's `HealthCheckable`, which providers and vector-store adapters may both
  implement). `None` when the store offers no such probe: the honest answer is
  "it does not say", not a guess dressed as a result.

A probe is cached for `CACHE_TTL_S` per `(workspace, store)` so a page that shows
health on every connection row cannot turn into a probe storm; `refresh` skips
the cache. The probe never searches — a health check that cost a query is one
nobody could afford to run often.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel
from tamtree_kernel.breaker import BreakerBoard, BreakerStatus
from tamtree_plugin_sdk.knowledge_provider import HealthCheckable

from tamtree_server.bounded_cache import BoundedTTLCache
from tamtree_server.retrieval_budget import RetrievalBudget

logger = logging.getLogger(__name__)

__all__ = ["CACHE_TTL_S", "StoreHealthOut", "check_store_health", "host_breakers", "host_budget"]

CACHE_TTL_S = 30.0

# R14: bounded; the expiry is on the caller-supplied `clock`, so no sweep here.
_cache: BoundedTTLCache[tuple[str, str], StoreHealthOut] = BoundedTTLCache(512, clock=None)
#: For a registry with no host (tests, ephemeral registries).
_LOCAL_BREAKERS = BreakerBoard()


def host_breakers(registry: Any) -> BreakerBoard:
    """This process's breakers (B1), off `registry.host`."""
    board = getattr(getattr(registry, "host", None), "breakers", None)
    return board if isinstance(board, BreakerBoard) else _LOCAL_BREAKERS


def host_budget(registry: Any) -> RetrievalBudget:
    """The deployment's retrieval budget (B2), off `registry.host`."""
    budget = getattr(getattr(registry, "host", None), "retrieval_budget", None)
    return budget if isinstance(budget, RetrievalBudget) else RetrievalBudget()


class StoreHealthOut(BaseModel):
    #: The store's own answer: `True`/`False`, or `None` when it offers no probe.
    ok: bool | None
    detail: str = ""
    latency_ms: float | None = None
    #: This process's breaker for the store (B1).
    breaker: Literal["healthy", "degraded", "open"]
    checked_at: datetime
    #: Whether this answer came from the cache rather than a fresh probe.
    cached: bool = False


async def check_store_health(
    store: Any,
    *,
    workspace_id: str,
    key: str,
    breakers: BreakerBoard,
    budget: RetrievalBudget,
    refresh: bool = False,
    clock: Any = time.monotonic,
) -> StoreHealthOut:
    """Probe `store` (an adapter bound to a connection, or a provider), cached.

    `key` is the breaker key retrieval uses (`connection:<id>`,
    `provider:<name>`), so the two answers are about the same thing.
    """
    breaker: BreakerStatus = breakers.status(workspace_id, key)
    cache_key = (workspace_id, key)
    hit = _cache.get(cache_key)
    if hit is not None and not refresh and clock() < hit[0]:
        return hit[1].model_copy(update={"breaker": breaker, "cached": True})

    if not isinstance(store, HealthCheckable):
        result = StoreHealthOut(
            ok=None,
            detail="this store does not report its health",
            breaker=breaker,
            checked_at=datetime.now(UTC),
        )
    else:
        started = clock()
        try:
            probe = await asyncio.wait_for(store.health(), timeout=budget.timeout_s)
            result = StoreHealthOut(
                ok=probe.ok,
                detail=probe.detail,
                latency_ms=probe.latency_ms
                if probe.latency_ms is not None
                else (clock() - started) * 1000,
                breaker=breaker,
                checked_at=datetime.now(UTC),
            )
        except TimeoutError:
            result = StoreHealthOut(
                ok=False,
                detail=f"no answer within {budget.timeout_s:g}s",
                breaker=breaker,
                checked_at=datetime.now(UTC),
            )
        except Exception as error:
            # 3.1: the type and what to do, never the raw text — a store
            # client's message can quote an internal address or a response
            # body, which is an oracle for whoever is pointing connections
            # around. The whole of it goes to the log for an operator.
            logger.warning("store health probe failed for %s", cache_key, exc_info=True)
            result = StoreHealthOut(
                ok=False,
                detail=f"Could not reach the store ({type(error).__name__}).",
                breaker=breaker,
                checked_at=datetime.now(UTC),
            )
    _cache[cache_key] = (clock() + CACHE_TTL_S, result)
    return result
