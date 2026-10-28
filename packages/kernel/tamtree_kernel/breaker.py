"""knowledge-plugins B1 (ADR D3): an in-process circuit breaker per knowledge store.

Knowledge lives only in the customer's store (ADR D1), so a store that is down is
something every search will hit until it comes back. Without a breaker each of
those searches waits out its own timeout and retries; with one, the first few
failures open the circuit and the rest are refused at once with a clear
`StoreUnavailableError`, then one probe is let through after a cooldown to see
whether the store is back.

Keyed `(workspace_id, target)`, where the target is a vector-store connection id
or a provider name: one workspace's broken store never opens another's circuit,
and two KBs on the same connection share one.

**In-process, deliberately.** Each API and worker process keeps its own board.
A shared breaker (Redis) would coordinate faster but would add a dependency on the
one failure path that must stay simple; a process that has not seen the failures
yet simply finds out on its own first few calls. The board is reached through
`registry.host` so `/api/extensions` and connection rows can show the state.

States, as Studio shows them:
- `healthy` — closed, no recent failure.
- `degraded` — closed with recent failures below the threshold, or half-open
  (one probe allowed through).
- `open` — refusing calls until the cooldown passes.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

__all__ = [
    "BreakerBoard",
    "BreakerOpenError",
    "BreakerPolicy",
    "BreakerStatus",
    "CircuitBreaker",
]

BreakerStatus = Literal["healthy", "degraded", "open"]


class BreakerOpenError(Exception):
    """The circuit for `target` is open: the call was not attempted."""

    def __init__(self, target: str, retry_after_s: float) -> None:
        self.target = target
        self.retry_after_s = retry_after_s
        super().__init__(f"{target} failed repeatedly; not retrying for {retry_after_s:.0f}s")


@dataclass(frozen=True)
class BreakerPolicy:
    #: Failures within `window_s` that open the circuit.
    failure_threshold: int = 5
    window_s: float = 60.0
    #: How long an open circuit refuses calls before letting one probe through.
    cooldown_s: float = 30.0


@dataclass
class CircuitBreaker:
    """One target's breaker. Not thread-safe by design: an asyncio process
    calls it from one thread, and every mutation is a few synchronous lines."""

    policy: BreakerPolicy = field(default_factory=BreakerPolicy)
    clock: Callable[[], float] = time.monotonic
    _failures: deque[float] = field(default_factory=deque)
    _opened_at: float | None = None
    _probing: bool = False

    def before_call(self, target: str) -> None:
        """Raise `BreakerOpenError` if the circuit refuses this call.

        After the cooldown one call is let through as a probe (half-open);
        concurrent calls during that probe are still refused, so a store that is
        coming back up is not hit by the whole backlog at once.
        """
        if self._opened_at is None:
            return
        elapsed = self.clock() - self._opened_at
        if elapsed < self.policy.cooldown_s or self._probing:
            raise BreakerOpenError(target, max(self.policy.cooldown_s - elapsed, 0.0))
        self._probing = True

    def record_success(self) -> None:
        self._failures.clear()
        self._opened_at = None
        self._probing = False

    def record_failure(self) -> None:
        now = self.clock()
        if self._probing:
            # The probe failed: open again for a full cooldown.
            self._opened_at = now
            self._probing = False
            return
        self._failures.append(now)
        self._trim(now)
        if len(self._failures) >= self.policy.failure_threshold:
            self._opened_at = now

    def status(self) -> BreakerStatus:
        now = self.clock()
        if self._opened_at is not None:
            if self._probing or now - self._opened_at >= self.policy.cooldown_s:
                return "degraded"
            return "open"
        self._trim(now)
        return "degraded" if self._failures else "healthy"

    def _trim(self, now: float) -> None:
        while self._failures and now - self._failures[0] > self.policy.window_s:
            self._failures.popleft()


@dataclass
class BreakerBoard:
    """Every breaker in this process, by `(workspace_id, target)`."""

    policy: BreakerPolicy = field(default_factory=BreakerPolicy)
    clock: Callable[[], float] = time.monotonic
    _breakers: dict[tuple[str, str], CircuitBreaker] = field(default_factory=dict)

    def get(self, workspace_id: str, target: str) -> CircuitBreaker:
        key = (workspace_id, target)
        breaker = self._breakers.get(key)
        if breaker is None:
            breaker = CircuitBreaker(policy=self.policy, clock=self.clock)
            self._breakers[key] = breaker
        return breaker

    def status(self, workspace_id: str, target: str) -> BreakerStatus:
        """`healthy` for a target this process has never called."""
        breaker = self._breakers.get((workspace_id, target))
        return breaker.status() if breaker is not None else "healthy"
