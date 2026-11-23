"""D4 (crew economy): the replay gate for crew workflows.

A crew conversation can be parked across a deploy, and until Worker
Versioning exists the only thing that keeps it alive is that the new code
replays its history. The other crew replay tests record a history and replay
it on the same code, which can never fail on a change. These replay histories
committed from an earlier release against today's `CrewWorkflow` and
`CrewMemberWorkflow`, so reordering a command fails here first.

The fixtures live in `data/histories/crew/`, one file per workflow execution.
Record a missing scenario with:

    RECORD_CREW_HISTORIES=1 uv run pytest packages/engine/tests/test_crew_replay.py

Recording never overwrites a file. A fixture is added, never regenerated: when
behaviour changes on purpose, gate the change on `workflow.patched` so the old
histories still replay, and record the new behaviour under a new scenario name.
See "Rules for workflow code" in https://docs.tamtree.io/contributing/deep-dives/temporal/."""

import contextlib
import json
import os
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any

import pytest
from tamtree_engine import (
    TQ_DEFAULT,
    TQ_TOOL,
    CrewMemberWorkflow,
    CrewWorkflow,
    RuntimeContext,
)
from tamtree_engine.temporal import _WORKFLOW_RUNNER, create_worker
from temporalio.client import Client, WorkflowHandle, WorkflowHistory
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Replayer

from .test_crew_members import (
    _FINAL,
    CrewRunner,
    SlowTools,
    _answer,
    _ctx,
    _delegate,
    _parked,
    _run,
    _tool,
)
from .test_crew_workflow import _await_parked, crew_flow

CREW_HISTORY_DIR = Path(__file__).parent / "data" / "histories" / "crew"
RECORD = os.environ.get("RECORD_CREW_HISTORIES") == "1"

_ASK = {"kind": "awaiting_human", "turns_used": 1, "prompt": "Which region?"}
_ROLL = {"kind": "turn_budget", "turns_used": 10}

# One scenario per shape a parked or running crew can be in when a deploy
# lands. Each records the lead's execution and any member child it names.
Recorder = Callable[[Client, str], Awaitable[dict[str, WorkflowHandle[Any, Any]]]]


async def _workers(stack: AsyncExitStack, client: Client, ctx: RuntimeContext) -> None:
    await stack.enter_async_context(create_worker(client, ctx, TQ_DEFAULT))
    await stack.enter_async_context(create_worker(client, ctx, TQ_TOOL))


async def _to_the_end(client: Client, ctx: RuntimeContext, run_id: str) -> Any:
    async with AsyncExitStack() as stack:
        await _workers(stack, client, ctx)
        handle = await client.start_workflow(
            CrewWorkflow.run, _run(run_id), id=f"wf-{run_id}", task_queue=TQ_DEFAULT
        )
        await handle.result()
        return handle


async def _lead_parallel_tools(client: Client, run_id: str) -> dict[str, Any]:
    runner = CrewRunner([_parked(_tool("t-a"), _tool("t-b")), _FINAL])
    lead = await _to_the_end(client, _ctx(runner, SlowTools()), run_id)
    return {"lead": lead}


async def _lead_three_members(client: Client, run_id: str) -> dict[str, Any]:
    runner = CrewRunner(
        [_parked(_delegate("call-a"), _delegate("call-b"), _delegate("call-c")), _FINAL],
        {
            "call-a": [_answer("A.")],
            "call-b": [_parked(_tool("call-b")), _answer("B.", read_untrusted=True)],
            "call-c": [_answer("C.")],
        },
    )
    lead = await _to_the_end(client, _ctx(runner, SlowTools()), run_id)
    member = client.get_workflow_handle(f"wf-{run_id}:m:1:call-b")
    return {"lead": lead, "member-call-b": member}


async def _parked_until(
    client: Client, ctx: RuntimeContext, run_id: str
) -> WorkflowHandle[Any, Any]:
    """Start the crew and return once it waits on a person. The history ends
    in the wait, which is what a deploy finds."""
    async with AsyncExitStack() as stack:
        await _workers(stack, client, ctx)
        handle = await client.start_workflow(
            CrewWorkflow.run, _run(run_id), id=f"wf-{run_id}", task_queue=TQ_DEFAULT
        )
        await _await_parked(handle)
        return handle


async def _lead_parked_on_person(client: Client, run_id: str) -> dict[str, Any]:
    runner = CrewRunner([_ASK, _FINAL])
    return {"lead": await _parked_until(client, _ctx(runner), run_id)}


async def _member_parked_on_person(client: Client, run_id: str) -> dict[str, Any]:
    runner = CrewRunner(
        [_parked(_delegate("call-a")), _FINAL], {"call-a": [_ASK, _answer("EU it is.")]}
    )
    lead = await _parked_until(client, _ctx(runner), run_id)
    member = client.get_workflow_handle(f"wf-{run_id}:m:1:call-a")
    return {"lead": lead, "member-call-a": member}


async def _rolled_over(client: Client, run_id: str) -> dict[str, Any]:
    """The first execution only: it ends in Continue-As-New at 40 turns."""
    runner = CrewRunner([_ROLL, _ROLL, _ROLL, _ROLL, _FINAL])
    lead = await _to_the_end(client, _ctx(runner, flow=crew_flow(max_iterations=100)), run_id)
    first = client.get_workflow_handle(lead.id, run_id=lead.first_execution_run_id)
    return {"lead": first}


async def _member_runs_long(client: Client, run_id: str) -> dict[str, Any]:
    """Crew economy C3: a member that runs 14 tool steps before it answers,
    more than the member step limit C3 introduces (12). Recorded before C3,
    so its limit and last-step flag are checked against a history they did
    not write."""
    steps = [_parked(_tool(f"call-a-{n}")) for n in range(14)]
    runner = CrewRunner([_parked(_delegate("call-a")), _FINAL], {"call-a": [*steps, _answer("A.")]})
    flow = crew_flow(max_iterations=30)
    lead = await _to_the_end(client, _ctx(runner, SlowTools(), flow=flow), run_id)
    member = client.get_workflow_handle(f"wf-{run_id}:m:1:call-a")
    return {"lead": lead, "member-call-a": member}


SCENARIOS: dict[str, Recorder] = {
    "member-runs-long": _member_runs_long,
    "lead-parallel-tools": _lead_parallel_tools,
    "lead-three-members": _lead_three_members,
    "lead-parked-on-person": _lead_parked_on_person,
    "member-parked-on-person": _member_parked_on_person,
    "rolled-over": _rolled_over,
}


@pytest.fixture(scope="module")
async def env() -> AsyncIterator[WorkflowEnvironment]:
    environment = await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    )
    try:
        yield environment
    finally:
        await environment.shutdown()


def _fixture_files() -> list[Path]:
    return sorted(CREW_HISTORY_DIR.glob("*.json"))


@pytest.mark.skipif(not RECORD, reason="records missing fixtures only when asked")
@pytest.mark.parametrize("scenario", sorted(SCENARIOS))
async def test_record_missing_crew_histories(env: WorkflowEnvironment, scenario: str) -> None:
    if any(CREW_HISTORY_DIR.glob(f"{scenario}.*.json")):
        pytest.skip(f"{scenario} is committed; fixtures are never regenerated")
    handles = await SCENARIOS[scenario](env.client, f"replay-{scenario}")
    CREW_HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    for part, handle in handles.items():
        history = await handle.fetch_history()
        # The id travels with the history: a member's child id is derived
        # from its lead's, so replay under another id is a false failure.
        document = {"workflowId": handle.id, **history.to_json_dict()}
        path = CREW_HISTORY_DIR / f"{scenario}.{part}.json"
        path.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n")
    for handle in handles.values():  # a parked run would otherwise outlive the test
        with contextlib.suppress(Exception):  # already closed
            await handle.terminate("recorded")


def test_every_scenario_has_a_committed_history() -> None:
    committed = {path.name.split(".")[0] for path in _fixture_files()}
    missing = sorted(set(SCENARIOS) - committed)
    assert not missing, f"no committed history for {missing}; record with RECORD_CREW_HISTORIES=1"


@pytest.mark.parametrize("path", _fixture_files(), ids=lambda path: path.stem)
async def test_committed_crew_history_replays_on_current_code(path: Path) -> None:
    """A failure here means the change would break a crew run that is open
    when it is deployed. Gate the change on `workflow.patched`; do not
    re-record the fixture."""
    replayer = Replayer(
        workflows=[CrewWorkflow, CrewMemberWorkflow],
        data_converter=pydantic_data_converter,
        workflow_runner=_WORKFLOW_RUNNER,
    )
    document = json.loads(path.read_text())
    workflow_id = document.pop("workflowId")
    await replayer.replay_workflow(WorkflowHistory.from_json(workflow_id, document))
