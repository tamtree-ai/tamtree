"""Knowledge indexing 1.2: a long plugin stage keeps the ingest heartbeating.

A stage may run for its whole 600 s budget, far past the activity's 90 s
heartbeat window, and a cancel (a document deleted mid-ingest) only reaches an
activity through a heartbeat."""

from __future__ import annotations

import asyncio

import pytest
from tamtree_server import knowledge_pipeline
from tamtree_server.knowledge_pipeline import STAGE_HEARTBEAT, run_stage


async def test_a_long_stage_beats_while_it_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(knowledge_pipeline, "STAGE_BEAT_INTERVAL_S", 0.01)
    beats: list[int] = []
    token = STAGE_HEARTBEAT.set(lambda: beats.append(1))
    try:

        async def slow() -> str:
            await asyncio.sleep(0.1)
            return "parsed"

        result = await run_stage(
            kind="parser", name="slow", call=slow, fallback=None, on_error="fail", warnings=[]
        )
    finally:
        STAGE_HEARTBEAT.reset(token)

    assert result == "parsed"
    assert len(beats) >= 3


async def test_the_ticker_stops_with_the_stage(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(knowledge_pipeline, "STAGE_BEAT_INTERVAL_S", 0.01)
    beats: list[int] = []
    token = STAGE_HEARTBEAT.set(lambda: beats.append(1))
    try:

        async def quick() -> str:
            return "done"

        await run_stage(
            kind="parser", name="quick", call=quick, fallback=None, on_error="fail", warnings=[]
        )
        after = len(beats)
        await asyncio.sleep(0.05)
    finally:
        STAGE_HEARTBEAT.reset(token)

    assert len(beats) == after


async def test_no_heartbeat_outside_an_ingest() -> None:
    async def stage() -> int:
        return 1

    assert STAGE_HEARTBEAT.get() is None
    assert (
        await run_stage(
            kind="chunker", name="x", call=stage, fallback=None, on_error="fail", warnings=[]
        )
        == 1
    )
