"""Crew segment resilience A1: the progress-gated heartbeat ticker.

Real (tiny) intervals rather than a fake event loop — the ticker is a plain
asyncio task, and what matters is how it interleaves with the body."""

import asyncio
from typing import Any

import pytest
from langchain_core.messages import ToolMessage
from tamtree_ai.events import CrewEventEmitter, Delegation, reset_delegation, set_delegation
from tamtree_ai.progress import ProgressMiddleware, SegmentProgress, heartbeating
from tamtree_kernel.errors import TamtreeRunError

_TICK = 0.01
_STALL = 0.08


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


async def test_a_busy_segment_keeps_beating_past_the_stall_budget() -> None:
    """A parallel delegation is one superstep: the body runs far longer than
    the stall budget, but keeps making progress, so it beats and completes."""
    beats: list[None] = []
    progress = SegmentProgress()
    async with heartbeating(lambda: beats.append(None), progress, interval_s=_TICK, stall_s=_STALL):
        for _ in range(30):  # ~3x the stall budget
            await asyncio.sleep(_TICK)
            progress.touch()
    assert len(beats) >= 10


async def test_a_silent_segment_is_cancelled_and_fails_retryably() -> None:
    """No progress for the stall budget: the ticker stops beating, cancels
    the body itself (so it cannot run on beside its retry) and raises a
    retryable error in its place."""
    reached_end = False
    progress = SegmentProgress()
    with pytest.raises(TamtreeRunError) as raised:
        async with heartbeating(lambda: None, progress, interval_s=_TICK, stall_s=_STALL):
            await asyncio.sleep(10)  # a hung model call
            reached_end = True
    assert not reached_end
    assert raised.value.error.code == "transient.segment_stalled"
    assert raised.value.error.retryable
    current = asyncio.current_task()
    assert current is not None and current.cancelling() == 0  # our cancel was absorbed


async def test_a_cancel_that_is_not_ours_passes_through() -> None:
    """Temporal's cancel (delivered on a heartbeat) must stay a cancel — the
    workflow reads it as a Stop, not a failed segment."""
    progress = SegmentProgress()

    async def body() -> None:
        async with heartbeating(lambda: None, progress, interval_s=_TICK, stall_s=10):
            await asyncio.sleep(10)

    task = asyncio.ensure_future(body())
    await asyncio.sleep(_TICK * 3)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_member_events_past_the_cap_still_count_as_progress(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The evidence run's two busiest members both hit `MEMBER_EVENT_CAP`;
    an event-only gate would have gone quiet on exactly them."""
    from tamtree_ai import events as crew_events

    monkeypatch.setattr(crew_events, "MEMBER_EVENT_CAP", 2)
    clock = _Clock()
    emitter = CrewEventEmitter(run_id="run-1", workspace_id="ws-1", sink=None)
    emitter.progress = SegmentProgress(clock)
    scope = set_delegation(Delegation(delegation_id="call-task", member="looper"))
    try:
        for n in range(5):
            clock.now += 100
            await emitter.on_member_act("looper", "lookup", f"call-{n}")
            assert emitter.progress.idle_s() == 0  # held back, but counted
    finally:
        reset_delegation(scope)


async def test_the_middleware_stamps_a_call_as_it_starts_and_ends() -> None:
    clock = _Clock()
    progress = SegmentProgress(clock)
    middleware = ProgressMiddleware(progress)
    seen: list[float] = []

    async def handler(request: Any) -> ToolMessage:
        seen.append(progress.idle_s())  # stamped on the way in
        clock.now += 250  # a long fetch
        return ToolMessage(content="ok", tool_call_id="t-1")

    clock.now = 100
    await middleware.awrap_tool_call(Any, handler)  # type: ignore[arg-type]
    assert seen == [0]
    assert progress.idle_s() == 0  # and on the way out


async def test_a_call_that_raises_still_stamps_on_the_way_out() -> None:
    clock = _Clock()
    progress = SegmentProgress(clock)
    middleware = ProgressMiddleware(progress)

    async def handler(request: Any) -> Any:
        clock.now += 50
        raise RuntimeError("provider down")

    with pytest.raises(RuntimeError):
        await middleware.awrap_model_call(Any, handler)  # type: ignore[arg-type]
    assert progress.idle_s() == 0
