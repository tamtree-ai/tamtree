"""SEC5 (security sweep S2): a crew step inherits trust from its run's trigger.

A pipeline's crew node used to start its child crew with `untrusted_channel`
left at False, whatever started the run. So an anonymous webhook body handed to
an agent as its opening message could steer a side-effecting tool call with no
approval. The child now carries `untrusted_channel=True` whenever the run came
in on an external channel (anything but a schedule, an eval or a plain API
run), and the change is gated on `workflow.patched` so a pipeline that was
already waiting on a crew child when the release lands replays cleanly.

Re-record the committed pre-change history (only ever on the old code):

    UPDATE_GOLDENS=1 uv run pytest packages/engine/tests/test_crew_node_trust.py
"""

import json
import os
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from tamtree_engine import (
    TQ_DEFAULT,
    InMemoryObjectStore,
    PipelineWorkflow,
    RunInput,
)
from tamtree_engine.models import RunOrigin, untrusted_trigger
from tamtree_engine.temporal import _WORKFLOW_RUNNER
from temporalio.client import Client, WorkflowHistory
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Replayer

from .test_nesting import (
    BudgetedRunStore,
    ScriptedCrewRunner,
    _both_workers,
    _crew_flow,
    _ctx,
    _pipeline_with_crew,
)

HISTORY = Path(__file__).parent / "data" / "histories" / "crew-node-pre-sec5.json"
UPDATE_GOLDENS = os.environ.get("UPDATE_GOLDENS") == "1"


class OriginRunStore(BudgetedRunStore):
    """The nesting double, told what started the run."""

    def __init__(self, origin: RunOrigin | None) -> None:
        super().__init__()
        self.origin = origin

    async def run_origin(self, workspace_id: str, run_id: str) -> RunOrigin | None:
        return self.origin


@pytest.fixture(scope="module")
async def env() -> AsyncIterator[WorkflowEnvironment]:
    environment = await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    )
    try:
        yield environment
    finally:
        await environment.shutdown()


@pytest.fixture
def client(env: WorkflowEnvironment) -> Client:
    return env.client


def _answer() -> dict[str, Any]:
    return {"kind": "final_answer", "turns_used": 1, "answer": "done", "steps": []}


async def _run_crew_node(
    client: Client, runs: BudgetedRunStore, run_id: str
) -> tuple[ScriptedCrewRunner, Any]:
    runner = ScriptedCrewRunner([_answer()])
    ctx = _ctx(
        {("flow-pipe", 1): _pipeline_with_crew(), ("flow-crew", 1): _crew_flow()},
        runs,
        runner,
        InMemoryObjectStore(),
    )
    run = RunInput(run_id=run_id, flow_id="flow-pipe", flow_version=1, workspace_id="ws-1")
    async with _both_workers(client, ctx):
        handle = await client.start_workflow(
            PipelineWorkflow.run, run, id=f"wf-{run_id}", task_queue=TQ_DEFAULT
        )
        output = await handle.result()
    assert output.status == "succeeded"
    return runner, handle


# -- which triggers are external ------------------------------------------------


@pytest.mark.parametrize(
    ("trigger_type", "end_user_id", "untrusted"),
    [
        ("schedule", None, False),
        ("eval", None, False),
        ("api", None, False),  # an API key or the editor's own run
        ("api", "eu-1", True),  # an end user's run through /v1
        ("webhook", None, True),
        ("polling", None, True),  # an inbox or a feed: someone else's text
        ("digest", None, True),  # batched trigger events
        ("chat", None, True),
        ("error", None, True),  # carries the failed run's (possibly external) data
        ("something-new", None, True),  # unknown fails closed
        (None, None, True),
    ],
)
def test_untrusted_trigger_is_an_allow_list(
    trigger_type: str | None, end_user_id: str | None, untrusted: bool
) -> None:
    assert untrusted_trigger(RunOrigin(trigger_type=trigger_type, end_user_id=end_user_id)) is (
        untrusted
    )


# -- the crew child carries it ------------------------------------------------


async def test_a_webhook_run_s_crew_child_is_untrusted(client: Client) -> None:
    runs = OriginRunStore(RunOrigin(trigger_type="webhook"))
    runner, _ = await _run_crew_node(client, runs, "run-sec5-webhook")
    assert runner.calls[0]["run"]["untrusted_channel"] is True


async def test_a_manual_run_s_crew_child_stays_trusted(client: Client) -> None:
    runs = OriginRunStore(RunOrigin(trigger_type="api"))
    runner, _ = await _run_crew_node(client, runs, "run-sec5-manual")
    assert runner.calls[0]["run"]["untrusted_channel"] is False


async def test_an_unknown_run_is_untrusted(client: Client) -> None:
    """No row (or a store that cannot say) fails closed."""
    runs = OriginRunStore(None)
    runner, _ = await _run_crew_node(client, runs, "run-sec5-unknown")
    assert runner.calls[0]["run"]["untrusted_channel"] is True


# -- replay ------------------------------------------------------------------


async def test_a_pre_sec5_crew_node_history_replays(client: Client) -> None:
    """A pipeline recorded before SEC5 (its `stage_crew_input` returned
    nothing, no patch marker) replays on today's code."""
    if UPDATE_GOLDENS:
        _, handle = await _run_crew_node(client, BudgetedRunStore(), "run-history-crew-node")
        history = await handle.fetch_history()
        HISTORY.write_text(json.dumps(history.to_json_dict(), indent=2, sort_keys=True) + "\n")
    assert HISTORY.exists(), f"missing {HISTORY.name}; record it on pre-SEC5 code"
    await _replayer().replay_workflow(
        WorkflowHistory.from_json("wf-run-history-crew-node", HISTORY.read_text())
    )


async def test_a_post_sec5_crew_node_history_replays(client: Client) -> None:
    _, handle = await _run_crew_node(
        client, OriginRunStore(RunOrigin(trigger_type="webhook")), "run-sec5-replay"
    )
    await _replayer().replay_workflow(await handle.fetch_history())


def _replayer() -> Replayer:
    return Replayer(
        workflows=[PipelineWorkflow],
        data_converter=pydantic_data_converter,
        workflow_runner=_WORKFLOW_RUNNER,
    )
