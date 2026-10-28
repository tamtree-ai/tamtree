"""knowledge-plugins B1: the per-store circuit breaker, on a fake clock."""

import pytest
from tamtree_kernel.breaker import BreakerBoard, BreakerOpenError, BreakerPolicy


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _board(clock: Clock) -> BreakerBoard:
    return BreakerBoard(
        policy=BreakerPolicy(failure_threshold=3, window_s=60, cooldown_s=30), clock=clock
    )


def test_a_target_never_called_is_healthy() -> None:
    assert _board(Clock()).status("ws", "conn") == "healthy"


def test_failures_below_the_threshold_are_degraded_not_open() -> None:
    clock = Clock()
    breaker = _board(clock).get("ws", "conn")
    breaker.record_failure()
    breaker.record_failure()
    assert breaker.status() == "degraded"
    breaker.before_call("conn")  # still allowed


def test_the_threshold_opens_the_circuit_and_calls_are_refused() -> None:
    clock = Clock()
    breaker = _board(clock).get("ws", "conn")
    for _ in range(3):
        breaker.record_failure()
    assert breaker.status() == "open"
    with pytest.raises(BreakerOpenError, match="conn") as refused:
        breaker.before_call("conn")
    assert 0 < refused.value.retry_after_s <= 30


def test_failures_outside_the_window_do_not_count() -> None:
    clock = Clock()
    breaker = _board(clock).get("ws", "conn")
    breaker.record_failure()
    breaker.record_failure()
    clock.now += 61
    breaker.record_failure()
    assert breaker.status() == "degraded"


def test_after_the_cooldown_one_probe_goes_through_and_others_wait() -> None:
    clock = Clock()
    breaker = _board(clock).get("ws", "conn")
    for _ in range(3):
        breaker.record_failure()
    clock.now += 31
    breaker.before_call("conn")  # the probe
    with pytest.raises(BreakerOpenError):
        breaker.before_call("conn")  # a second caller during the probe
    assert breaker.status() == "degraded"


def test_a_successful_probe_closes_the_circuit() -> None:
    clock = Clock()
    breaker = _board(clock).get("ws", "conn")
    for _ in range(3):
        breaker.record_failure()
    clock.now += 31
    breaker.before_call("conn")
    breaker.record_success()
    assert breaker.status() == "healthy"
    breaker.before_call("conn")


def test_a_failed_probe_opens_it_for_another_full_cooldown() -> None:
    clock = Clock()
    breaker = _board(clock).get("ws", "conn")
    for _ in range(3):
        breaker.record_failure()
    clock.now += 31
    breaker.before_call("conn")
    breaker.record_failure()
    assert breaker.status() == "open"
    clock.now += 29
    with pytest.raises(BreakerOpenError):
        breaker.before_call("conn")


def test_workspaces_and_targets_do_not_share_a_circuit() -> None:
    clock = Clock()
    board = _board(clock)
    for _ in range(3):
        board.get("ws_a", "conn").record_failure()
    assert board.status("ws_a", "conn") == "open"
    assert board.status("ws_b", "conn") == "healthy"
    assert board.status("ws_a", "other") == "healthy"
    assert board.get("ws_a", "conn") is board.get("ws_a", "conn")
