"""Run lifecycle: `queued → running → (awaiting_human ↔ running) →
succeeded | failed | cancelled`. A parked run may also go straight to
`failed` (its resume broke) or `cancelled`.

Only the worker writes transitions (single writer); the API reads. Every
`RunStore` implementation enforces this table — an illegal jump is a bug,
not a race to be papered over.
"""

from typing import Literal

__all__ = [
    "RUN_STATUSES",
    "TERMINAL_STATUSES",
    "IllegalRunTransition",
    "RunLifecycleStatus",
    "validate_transition",
]

RunLifecycleStatus = Literal[
    "queued", "running", "awaiting_human", "succeeded", "failed", "cancelled"
]

RUN_STATUSES: tuple[RunLifecycleStatus, ...] = (
    "queued",
    "running",
    "awaiting_human",
    "succeeded",
    "failed",
    "cancelled",
)
TERMINAL_STATUSES: frozenset[RunLifecycleStatus] = frozenset({"succeeded", "failed", "cancelled"})

_ALLOWED: dict[RunLifecycleStatus, frozenset[RunLifecycleStatus]] = {
    "queued": frozenset({"running", "cancelled"}),
    "running": frozenset({"awaiting_human", "succeeded", "failed", "cancelled"}),
    # `failed` directly: resuming a parked run can fail before it is put back
    # to `running` (e.g. its draft snapshot is gone), and the workflow must
    # still be able to record that, or the row is left parked with nothing
    # behind it.
    "awaiting_human": frozenset({"running", "failed", "cancelled"}),
    "succeeded": frozenset(),
    "failed": frozenset(),
    "cancelled": frozenset(),
}


class IllegalRunTransition(ValueError):
    def __init__(self, current: str, new: str) -> None:
        super().__init__(f"illegal run status transition {current!r} -> {new!r}")
        self.current = current
        self.new = new


def validate_transition(current: RunLifecycleStatus, new: RunLifecycleStatus) -> bool:
    """True → apply the write; False → idempotent no-op (already there, e.g.
    an at-least-once activity retry); raises `IllegalRunTransition` on any
    jump outside."""
    if new == current:
        return False
    if new not in _ALLOWED[current]:
        raise IllegalRunTransition(current, new)
    return True
