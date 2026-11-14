"""O18 (crew step mode, H-6): a step is not held to MS4's per-worker cap.

`WorkspaceHeavyLimiter` rejects a workspace's segment past its cap, and the
rejection uses one of the segment's three attempts. A step is one model
call, and a crew's members step at once, so in the H-6 load test two crews
of one workspace delegating together failed their turns within seconds.
Steps are spread by the workspace `fairness_key` instead. (The in-process
path, which kept the cap, was removed 2026-11-09, O16.)"""

import asyncio
from collections.abc import Callable
from typing import Any

import pytest
from tamtree_engine import (
    CrewActivities,
    CrewSegmentInput,
    EngineSettings,
    InMemoryFlowProvider,
    InMemoryObjectStore,
    RuntimeContext,
)
from tamtree_kernel import PluginRegistry
from temporalio.testing import ActivityEnvironment

from .test_cost_budget import CREW_FLOW, CREW_RUN, BudgetedRunStore


class HeldRunner:
    """Holds every segment open until `release` is set, so two overlap."""

    def __init__(self) -> None:
        self.release = asyncio.Event()
        self.running = 0

    async def run_segment(
        self, segment: dict[str, Any], *, heartbeat: Callable[..., None], **_: Any
    ) -> dict[str, Any]:
        self.running += 1
        await self.release.wait()
        return {"kind": "turn_budget", "turns_used": 1, "steps": []}

    async def extract_memory(self, payload: dict[str, Any]) -> None:
        return None

    async def erase_threads(self, workspace_id: str, conversation_ids: list[str]) -> None:
        return None


def _segment() -> CrewSegmentInput:
    return CrewSegmentInput(run=CREW_RUN, thread_id=CREW_RUN.conversation_id, turn_budget=1)


async def _two_at_once() -> list[Any]:
    runner = HeldRunner()
    activities = CrewActivities(
        RuntimeContext(
            registry=PluginRegistry(),
            settings=EngineSettings(ws_max_concurrent_heavy=1),
            object_store=InMemoryObjectStore(),
            flows=InMemoryFlowProvider({("flow-crew", 1): CREW_FLOW}),
            runs=BudgetedRunStore(),
            crew=runner,
        )
    )
    first = asyncio.ensure_future(
        ActivityEnvironment().run(activities.run_crew_segment, _segment())
    )
    while runner.running < 1:
        await asyncio.sleep(0.01)
    second = asyncio.ensure_future(
        ActivityEnvironment().run(activities.run_crew_segment, _segment())
    )
    await asyncio.sleep(0.05)
    runner.release.set()
    return list(await asyncio.gather(first, second, return_exceptions=True))


async def test_two_steps_of_one_workspace_run_at_once_past_the_cap() -> None:
    results = await _two_at_once()
    assert not [r for r in results if isinstance(r, BaseException)]


@pytest.fixture(autouse=True)
def _no_reservations(monkeypatch: pytest.MonkeyPatch) -> None:
    """No cost cap here: the S4d hold is not what this pins."""
    monkeypatch.setattr(CrewActivities, "_reserves", lambda self, inp: False)
