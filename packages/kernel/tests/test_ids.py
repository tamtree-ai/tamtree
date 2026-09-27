"""P1.1: app-side UUIDv7 (§10.1 conventions)."""

import time

from tamtree_kernel import uuid7


def test_version_and_variant() -> None:
    value = uuid7()
    assert value.version == 7
    assert value.variant == "specified in RFC 4122"


def test_embeds_current_unix_millis() -> None:
    before_ms = time.time_ns() // 1_000_000
    embedded_ms = uuid7().int >> 80
    after_ms = time.time_ns() // 1_000_000
    assert before_ms <= embedded_ms <= after_ms


def test_time_ordered_across_milliseconds() -> None:
    first = uuid7()
    time.sleep(0.002)
    second = uuid7()
    assert first < second


def test_unique_in_bulk() -> None:
    batch = {uuid7() for _ in range(10_000)}
    assert len(batch) == 10_000
