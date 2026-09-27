"""P1.9 Temporal determinism suite (§13, §6.3): committed golden histories
replay cleanly against today's `PipelineWorkflow` code (the net that catches
a deploy breaking in-flight runs), in-flight logic changes version through
`workflow.patched()` (§6.12 discipline), and activity retries are idempotent
— a re-executed step neither duplicates output nor changes its result.

Regenerate the committed histories after an intentional workflow change:

    UPDATE_GOLDENS=1 uv run pytest packages/engine/tests/test_determinism.py
"""

import json
import os
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, ClassVar

import pytest
from tamtree_engine import (
    TQ_DEFAULT,
    EngineSettings,
    InMemoryObjectStore,
    PipelineActivities,
    PipelineWorkflow,
    RuntimeContext,
    step_output_key,
)
from tamtree_engine.models import HumanMessage, NodeStepInput, RunInput
from tamtree_engine.stores import InMemoryFlowProvider
from tamtree_engine.temporal import _WORKFLOW_RUNNER, create_worker
from tamtree_kernel import FlowDefinition, PluginRegistry
from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest
from tamtree_plugin_sdk.groups import GROUP_NODES
from temporalio import workflow
from temporalio.client import Client, WorkflowHistory
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import ActivityEnvironment, WorkflowEnvironment
from temporalio.worker import Replayer, UnsandboxedWorkflowRunner, Worker

HISTORY_DIR = Path(__file__).parent / "data" / "histories"
UPDATE_GOLDENS = os.environ.get("UPDATE_GOLDENS") == "1"


def _manifest(**overrides: Any) -> NodeManifest:
    base: dict[str, Any] = {
        "display_name": "Test",
        "description": "test node",
        "category": "test",
        "kind": "action",
        "inputs": [{"name": "main"}],
        "outputs": [{"name": "main"}],
        "params": [],
    }
    return NodeManifest.model_validate(base | overrides)


class EmitNode:
    manifest: ClassVar[NodeManifest] = _manifest(
        name="test.emit",
        kind="trigger",
        inputs=[],
        params=[{"name": "value", "label": "Value", "type": "string"}],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": [Item.model_validate({"json": {"value": ctx.param("value")}})]}


class TemplateNode:
    manifest: ClassVar[NodeManifest] = _manifest(
        name="test.template",
        params=[{"name": "text", "label": "Text", "type": "string"}],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": [Item.model_validate({"json": {"text": ctx.param("text")}})]}


class FailNode:
    manifest: ClassVar[NodeManifest] = _manifest(
        name="test.fail",
        outputs=[{"name": "main"}, {"name": "error", "type": "error"}],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        raise RuntimeError("boom")


class FlakyNode:
    """Fails the first activity attempt, succeeds on the retry."""

    manifest: ClassVar[NodeManifest] = _manifest(name="test.flaky")
    attempts: ClassVar[int] = 0

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        FlakyNode.attempts += 1
        if FlakyNode.attempts == 1:
            raise RuntimeError("transient failure")
        return {"main": ctx.input_items()}


class CaptureNode:
    manifest: ClassVar[NodeManifest] = _manifest(name="test.capture")
    received: ClassVar[dict[str, list[Item]]] = {}

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        items = ctx.input_items()
        CaptureNode.received[ctx.node_id] = items
        return {"main": items}


class WaitNode:
    """Manifest-only: Wait nodes are durable timers (§6.3) and never execute."""

    manifest: ClassVar[NodeManifest] = _manifest(
        name="tamtree.wait",
        params=[{"name": "seconds", "label": "Seconds", "type": "number"}],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        raise AssertionError("wait nodes never execute as activities")


class FanOutNode:
    """Emits three items, so the loop that consumes them runs three passes."""

    manifest: ClassVar[NodeManifest] = _manifest(name="test.fanout", kind="trigger", inputs=[])

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": [Item.model_validate({"json": {"value": n}}) for n in range(3)]}


class LoopSubjectNode:
    """Manifest-only, like `WaitNode`: a loop node is intercepted by the
    workflow and runs its body as child pipelines, never as an activity."""

    manifest: ClassVar[NodeManifest] = _manifest(
        name="tamtree.loop",
        outputs=[{"name": "main"}, {"name": "failed"}],
        params=[
            {"name": "flow_id", "label": "Loop body", "type": "string"},
            {"name": "batch_size", "label": "Items per pass", "type": "number"},
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        raise AssertionError("loop nodes never execute as activities")


class ApprovalSubjectNode:
    """Manifest-only, like `WaitNode`: an approval node parks in the workflow
    on a `human_input` signal and never executes as an activity."""

    manifest: ClassVar[NodeManifest] = _manifest(
        name="tamtree.approval",
        outputs=[{"name": "approved"}, {"name": "rejected"}],
        params=[
            {"name": "title", "label": "Headline", "type": "string"},
            {"name": "timeout_s", "label": "Wait for", "type": "number"},
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        raise AssertionError("approval nodes never execute as activities")


class SubflowTriggerNode:
    """The body flow's entry node — the contract a loop body must carry."""

    manifest: ClassVar[NodeManifest] = _manifest(
        name="tamtree.subworkflow_trigger", kind="trigger", inputs=[]
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": ctx.input_items() or [Item()]}


def _flow(
    nodes: list[dict[str, Any]], connections: list[dict[str, Any]], order: list[str]
) -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [{"position": (0.0, 0.0)} | node for node in nodes],
            "connections": connections,
            "nodes_in_order": order,
        }
    )


# The committed corpus: one linear expression flow, one durable-timer flow,
# one retry + error_output routing flow — the workflow-code paths whose
# histories a deploy must never break.
HISTORY_FLOWS: dict[str, FlowDefinition] = {
    "linear": _flow(
        nodes=[
            {"id": "emit", "type": "test.emit", "params": {"value": "Ada"}},
            {
                "id": "template",
                "type": "test.template",
                "params": {"text": "Hello {{ $json['value'] }}"},
            },
            {"id": "capture", "type": "test.capture"},
        ],
        connections=[
            {"from_node": "emit", "to_node": "template"},
            {"from_node": "template", "to_node": "capture"},
        ],
        order=["emit", "template", "capture"],
    ),
    "wait-timer": _flow(
        nodes=[
            {"id": "emit", "type": "test.emit", "params": {"value": "later"}},
            {"id": "pause", "type": "tamtree.wait", "params": {"seconds": 3600}},
            {"id": "capture", "type": "test.capture"},
        ],
        connections=[
            {"from_node": "emit", "to_node": "pause"},
            {"from_node": "pause", "to_node": "capture"},
        ],
        order=["emit", "pause", "capture"],
    ),
    "retry-error-output": _flow(
        nodes=[
            {"id": "emit", "type": "test.emit", "params": {"value": "x"}},
            {
                "id": "fail",
                "type": "test.fail",
                "settings": {
                    "on_error": "error_output",
                    "retry_on_fail": True,
                    "max_retries": 1,
                },
            },
            {"id": "after_error", "type": "test.capture"},
        ],
        connections=[
            {"from_node": "emit", "to_node": "fail"},
            {"from_node": "fail", "from_port": "error", "to_node": "after_error"},
        ],
        order=["emit", "fail", "after_error"],
    ),
    # §WS2 Loop: three passes of a body sub-flow, so the history carries the
    # stage/child/collect/finalize sequence `_run_loop` schedules. The one
    # workflow path whose event count depends on data, which is exactly why a
    # deploy must not be allowed to renumber it.
    "loop-for-each": _flow(
        nodes=[
            {"id": "emit", "type": "test.fanout"},
            {"id": "lp", "type": "tamtree.loop", "params": {"flow_id": "flow-body"}},
            {"id": "capture", "type": "test.capture"},
        ],
        connections=[
            {"from_node": "emit", "to_node": "lp"},
            {"from_node": "lp", "to_node": "capture"},
        ],
        order=["emit", "lp", "capture"],
    ),
    # §6.8 approval gate: the run parks on a signal mid-history. The park is a
    # `wait_condition` rather than a timer, so its history shape is unlike
    # `wait-timer`'s — and an in-flight run sitting on one is exactly the run a
    # deploy must not strand.
    "approval-gate": _flow(
        nodes=[
            {"id": "emit", "type": "test.emit", "params": {"value": "refund"}},
            {
                "id": "gate",
                "type": "tamtree.approval",
                "params": {"title": "Approve {{ $json['value'] }}?", "timeout_s": 3600},
            },
            {"id": "capture", "type": "test.capture"},
        ],
        connections=[
            {"from_node": "emit", "to_node": "gate"},
            {"from_node": "gate", "from_port": "approved", "to_node": "capture"},
        ],
        order=["emit", "gate", "capture"],
    ),
}

# Scenarios whose recording needs the run answered rather than merely awaited.
HISTORY_SIGNALS: dict[str, list[HumanMessage]] = {
    "approval-gate": [HumanMessage(decision="approve", decided_by="user:ada")],
}

# The body `loop-for-each` runs each pass. Kept out of `HISTORY_FLOWS` because
# it is not a subject in its own right — the parent's history is what replays.
LOOP_BODY = _flow(
    nodes=[
        {"id": "t", "type": "tamtree.subworkflow_trigger"},
        {"id": "w", "type": "test.template", "params": {"text": "pass {{ $json['value'] }}"}},
    ],
    connections=[{"from_node": "t", "to_node": "w"}],
    order=["t", "w"],
)


def _runtime(definition: FlowDefinition) -> tuple[RuntimeContext, InMemoryObjectStore]:
    registry = PluginRegistry()
    for impl in (
        EmitNode(),
        TemplateNode(),
        FailNode(),
        FlakyNode(),
        CaptureNode(),
        WaitNode(),
        ApprovalSubjectNode(),
        FanOutNode(),
        LoopSubjectNode(),
        SubflowTriggerNode(),
    ):
        registry.register(GROUP_NODES, impl.manifest.name, impl, plugin="test-plugin")
    store = InMemoryObjectStore()
    ctx = RuntimeContext(
        registry=registry,
        settings=EngineSettings(),
        object_store=store,
        flows=InMemoryFlowProvider({("flow-1", 1): definition, ("flow-body", 1): LOOP_BODY}),
    )
    return ctx, store


def _run_input(run_id: str) -> RunInput:
    return RunInput(run_id=run_id, flow_id="flow-1", flow_version=1, workspace_id="ws-1")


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


def _pipeline_replayer() -> Replayer:
    return Replayer(
        workflows=[PipelineWorkflow],
        data_converter=pydantic_data_converter,
        workflow_runner=_WORKFLOW_RUNNER,
    )


@pytest.mark.parametrize("name", sorted(HISTORY_FLOWS))
async def test_committed_history_replays_against_current_workflow_code(
    client: Client, name: str
) -> None:
    """Old histories x new code: the deploy-safety net. UPDATE_GOLDENS=1
    re-records; otherwise the committed JSON must replay without a
    nondeterminism error."""
    path = HISTORY_DIR / f"{name}.json"
    if UPDATE_GOLDENS:
        ctx, _ = _runtime(HISTORY_FLOWS[name])
        async with create_worker(client, ctx, TQ_DEFAULT):
            handle = await client.start_workflow(
                PipelineWorkflow.run,
                _run_input(f"run-history-{name}"),
                id=f"wf-history-{name}",
                task_queue=TQ_DEFAULT,
            )
            for message in HISTORY_SIGNALS.get(name, []):
                await handle.signal(PipelineWorkflow.human_input, message)
            await handle.result()
            history = await handle.fetch_history()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(history.to_json_dict(), indent=2, sort_keys=True) + "\n")
    assert path.exists(), f"missing committed history {path.name}; run with UPDATE_GOLDENS=1"
    await _pipeline_replayer().replay_workflow(
        WorkflowHistory.from_json(f"wf-history-{name}", path.read_text())
    )  # raises on nondeterminism


# -- §6.12 patching discipline ------------------------------------------------


@workflow.defn(name="PatchDemo")
class PatchDemoV1:
    """The workflow as it shipped before the logic change."""

    @workflow.run
    async def run(self) -> str:
        await workflow.sleep(60)
        return "before-patch"


@workflow.defn(name="PatchDemo")
class PatchDemoV2:
    """The same workflow after a deploy: the change is gated on
    `workflow.patched()`, so pre-deploy histories replay the old branch."""

    @workflow.run
    async def run(self) -> str:
        if workflow.patched("p1.9-patch-demo"):
            await workflow.sleep(30)
            return "after-patch"
        await workflow.sleep(60)
        return "before-patch"


async def test_patched_workflow_replays_old_history_and_runs_new_code(client: Client) -> None:
    # The demo workflows live in this test module, which the production
    # sandbox cannot re-import — run them unsandboxed; the PipelineWorkflow
    # replays above keep the production sandboxed runner.
    task_queue = "tq-patch-demo"
    async with Worker(
        client,
        task_queue=task_queue,
        workflows=[PatchDemoV1],
        workflow_runner=UnsandboxedWorkflowRunner(),
    ):
        handle = await client.start_workflow(
            PatchDemoV1.run, id="wf-patch-v1", task_queue=task_queue
        )
        assert await handle.result() == "before-patch"
        v1_history = await handle.fetch_history()

    # The patched code must replay the pre-deploy history deterministically…
    replayer = Replayer(
        workflows=[PatchDemoV2],
        data_converter=pydantic_data_converter,
        workflow_runner=UnsandboxedWorkflowRunner(),
    )
    await replayer.replay_workflow(v1_history)

    # …and fresh executions take the new branch.
    async with Worker(
        client,
        task_queue=task_queue,
        workflows=[PatchDemoV2],
        workflow_runner=UnsandboxedWorkflowRunner(),
    ):
        result = await client.execute_workflow(
            PatchDemoV2.run, id="wf-patch-v2", task_queue=task_queue
        )
    assert result == "after-patch"


# -- idempotent retries --------------------------------------------------------


async def test_run_node_activity_reexecution_is_idempotent() -> None:
    """A retried `run_node` (worker died after persisting, before completing)
    writes to the same deterministic key and returns the same StepResult —
    no duplicate output document, no divergent result."""
    definition = HISTORY_FLOWS["linear"]
    ctx, store = _runtime(definition)
    activities = PipelineActivities(ctx)
    activity_env = ActivityEnvironment()
    inp = NodeStepInput(run=_run_input("run-idem"), node_id="emit")

    first = await activity_env.run(activities.run_node, inp)
    doc_after_first = await store.get_json(step_output_key("ws-1", "run-idem", "emit"))
    second = await activity_env.run(activities.run_node, inp)
    doc_after_second = await store.get_json(step_output_key("ws-1", "run-idem", "emit"))

    assert first == second
    assert doc_after_first == doc_after_second
    assert first.output_ref == step_output_key("ws-1", "run-idem", "emit")


async def test_flaky_node_retry_does_not_duplicate_items(client: Client) -> None:
    flow = _flow(
        nodes=[
            {"id": "emit", "type": "test.emit", "params": {"value": "once"}},
            {
                "id": "flaky",
                "type": "test.flaky",
                "settings": {"retry_on_fail": True, "max_retries": 2},
            },
            {"id": "capture", "type": "test.capture"},
        ],
        connections=[
            {"from_node": "emit", "to_node": "flaky"},
            {"from_node": "flaky", "to_node": "capture"},
        ],
        order=["emit", "flaky", "capture"],
    )
    ctx, _ = _runtime(flow)
    FlakyNode.attempts = 0
    CaptureNode.received = {}
    async with create_worker(client, ctx, TQ_DEFAULT):
        result = await client.execute_workflow(
            PipelineWorkflow.run,
            _run_input("run-flaky"),
            id="wf-run-flaky",
            task_queue=TQ_DEFAULT,
        )
    assert result.status == "succeeded"
    assert FlakyNode.attempts == 2  # one failure, one successful retry
    (item,) = CaptureNode.received["capture"]  # exactly one copy downstream
    assert item.json_ == {"value": "once"}
