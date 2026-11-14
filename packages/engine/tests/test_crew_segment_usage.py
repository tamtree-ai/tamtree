"""Crew segment resilience A3: every attempt's spend is ledgered.

A crew segment that died used to record nothing — its usage rows were written
only when the segment returned — so a run's totals covered its last attempt
alone (the evidence run: ~538K input tokens spent, 42K recorded). The harness
now heartbeats its usage rows so far; these tests pin the activity's three
ways of ledgering them, each under the dying attempt's own number."""

import dataclasses
from collections.abc import Awaitable, Callable
from decimal import Decimal
from typing import Any

import pytest
from tamtree_engine import (
    CrewActivities,
    CrewSegmentInput,
    EngineSettings,
    InMemoryFlowProvider,
    InMemoryObjectStore,
    RuntimeContext,
    StepRecord,
)
from tamtree_engine.models import RecordSegmentUsageInput
from tamtree_kernel import PluginRegistry
from temporalio.testing import ActivityEnvironment

from .test_cost_budget import CREW_FLOW, CREW_RUN, BudgetedRunStore


class LedgerRunStore(BudgetedRunStore):
    """Keeps the ledger's insert-once guard: one row per
    `(run_id, node_id, attempt)`, later writes of the same key dropped."""

    async def record_step(self, record: StepRecord) -> None:
        key = (record.run_id, record.node_id, record.attempt)
        if any((r.run_id, r.node_id, r.attempt) == key for r in self.steps):
            return
        self.steps.append(record)


def _usage_row(tokens_in: int, tokens_out: int, node_id: str = "crew-usage:0") -> dict[str, Any]:
    return {
        "run_id": CREW_RUN.run_id,
        "workspace_id": CREW_RUN.workspace_id,
        "node_id": node_id,
        "node_type": "crew.usage",
        "step_index": 0,
        "status": "succeeded",
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "cost_usd": "0",
        "provider": "fake",
        "model": "fake-model",
    }


class ScriptedRunner:
    """SegmentRunner double: heartbeats `beats` as details, then raises
    `error` or returns `steps`."""

    def __init__(
        self,
        *,
        beats: list[list[dict[str, Any]]] | None = None,
        steps: list[dict[str, Any]] | None = None,
        error: BaseException | None = None,
    ) -> None:
        self.beats = beats or []
        self.steps = steps or []
        self.error = error

    async def run_segment(
        self,
        segment: dict[str, Any],
        *,
        heartbeat: Callable[..., None],
        reserve: Callable[[float], Awaitable[bool]] | None = None,
    ) -> dict[str, Any]:
        for rows in self.beats:
            heartbeat({"usage_steps": rows})
        if self.error is not None:
            raise self.error
        return {"kind": "turn_budget", "turns_used": 1, "steps": self.steps}

    async def extract_memory(self, payload: dict[str, Any]) -> None:
        return None

    async def erase_threads(self, workspace_id: str, conversation_ids: list[str]) -> None:
        return None


def _activities(runner: ScriptedRunner) -> tuple[CrewActivities, LedgerRunStore]:
    runs = LedgerRunStore()
    ctx = RuntimeContext(
        registry=PluginRegistry(),
        settings=EngineSettings(),
        object_store=InMemoryObjectStore(),
        flows=InMemoryFlowProvider({("flow-crew", 1): CREW_FLOW}),
        runs=runs,
        crew=runner,
    )
    return CrewActivities(ctx), runs


def _env(attempt: int = 1, details: list[Any] | None = None) -> ActivityEnvironment:
    env = ActivityEnvironment()
    env.info = dataclasses.replace(env.info, attempt=attempt, heartbeat_details=details or [])
    return env


SEGMENT = CrewSegmentInput(run=CREW_RUN, thread_id=CREW_RUN.conversation_id, turn_budget=10)


def _ledger(runs: LedgerRunStore) -> list[tuple[str, int, int]]:
    return [(r.node_id, r.attempt, r.tokens_in) for r in runs.steps]


async def test_heartbeats_carry_the_usage_stamped_with_the_attempt() -> None:
    activities, _ = _activities(ScriptedRunner(beats=[[_usage_row(10, 1)]]))
    env = _env(attempt=2)
    sent: list[Any] = []
    env.on_heartbeat = lambda *details: sent.extend(details)
    await env.run(activities.run_crew_segment, SEGMENT)
    assert sent == [{"usage_steps": [_usage_row(10, 1)], "attempt": 2}]


async def test_a_failing_attempt_ledgers_its_own_spend() -> None:
    """A stall, an error or a Stop: the attempt is still alive, so it records
    the last usage it heartbeated before the failure propagates."""
    runner = ScriptedRunner(
        beats=[[_usage_row(100, 10)], [_usage_row(400, 40), _usage_row(50, 5, "crew-usage:0:m")]],
        error=RuntimeError("segment stalled"),
    )
    activities, runs = _activities(runner)
    with pytest.raises(Exception):  # noqa: B017 — the boundary re-types it
        await _env().run(activities.run_crew_segment, SEGMENT)
    assert _ledger(runs) == [("crew-usage:0", 1, 400), ("crew-usage:0:m", 1, 50)]


async def test_the_next_attempt_ledgers_a_dead_one_from_its_heartbeats() -> None:
    """Attempt 1 died without a word (the worker went); Temporal kept its last
    heartbeat. Attempt 2 ledgers that as attempt 1, then its own as 2 — the
    run's total is the sum of both."""
    dead = [{"attempt": 1, "usage_steps": [_usage_row(400, 40)]}]
    activities, runs = _activities(ScriptedRunner(steps=[_usage_row(60, 6)]))
    await _env(attempt=2, details=dead).run(activities.run_crew_segment, SEGMENT)
    assert _ledger(runs) == [("crew-usage:0", 1, 400), ("crew-usage:0", 2, 60)]
    assert sum(r.tokens_in for r in runs.steps) == 460


async def test_details_seen_again_are_not_ledgered_twice() -> None:
    """Attempt 2 never beat, so attempt 3 sees attempt 1's details again; they
    carry attempt 1's number, so the ledger's guard drops the repeat."""
    dead = [{"attempt": 1, "usage_steps": [_usage_row(400, 40)]}]
    activities, runs = _activities(ScriptedRunner())
    await _env(attempt=2, details=dead).run(activities.run_crew_segment, SEGMENT)
    await _env(attempt=3, details=dead).run(activities.run_crew_segment, SEGMENT)
    assert _ledger(runs) == [("crew-usage:0", 1, 400)]


async def test_the_workflow_ledgers_a_dead_final_attempt() -> None:
    """The final attempt's own timeout: no attempt is left to read its
    heartbeat, so the workflow hands the details to `record_segment_usage`."""
    activities, runs = _activities(ScriptedRunner())
    details = [{"attempt": 3, "usage_steps": [_usage_row(70, 7)]}]
    await ActivityEnvironment().run(
        activities.record_segment_usage, RecordSegmentUsageInput(segment=SEGMENT, details=details)
    )
    assert _ledger(runs) == [("crew-usage:0", 3, 70)]
    assert runs.steps[0].cost_usd == Decimal(0)


class SeeingRunner(ScriptedRunner):
    """Keeps the segment it was handed."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.seen: list[dict[str, Any]] = []

    async def run_segment(
        self,
        segment: dict[str, Any],
        *,
        heartbeat: Callable[..., None],
        reserve: Callable[[float], Awaitable[bool]] | None = None,
    ) -> dict[str, Any]:
        self.seen.append(segment)
        return await super().run_segment(segment, heartbeat=heartbeat)


async def test_the_harness_gets_the_runs_spend_before_this_attempt() -> None:
    """Answer delivery C1: segment 0 finished, segment 1's first attempt died.
    Its retry is handed both — the dead attempt ledgered first — so the live
    `usage` figure it publishes starts from the run's total, not zero."""
    runner = SeeingRunner(steps=[_usage_row(60, 6, "crew-usage:1")])
    activities, runs = _activities(runner)
    await runs.record_step(StepRecord.model_validate(_usage_row(7, 1, "crew-usage:0")))
    dead = [{"attempt": 1, "usage_steps": [_usage_row(100, 10, "crew-usage:1")]}]
    second = SEGMENT.model_copy(update={"segment_seq": 1})
    await _env(attempt=2, details=dead).run(activities.run_crew_segment, second)

    base = runner.seen[-1]["usage_base"]
    assert (base["tokens_in"], base["tokens_out"]) == (107, 11)
    # The retry's own rows are still its own: nothing counted twice.
    assert sum(r.tokens_in for r in runs.steps) == 167
