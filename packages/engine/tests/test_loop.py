"""§WS2 Loop — a pipeline step that runs another pipeline over and over.

Time-skipping workflow tests over the real child wiring. The graph stays
acyclic: iteration lives in `PipelineWorkflow._run_loop`, each pass is an
ordinary child pipeline under a `{node}:{k}.` prefix, and the two modes are
proved end to end — `for_each` batching with per-pass error isolation, and
do-while repetition whose condition is resolved in an activity against the
pass's output and the run's `$vars`.
"""

from collections.abc import AsyncIterator, Iterator
from decimal import Decimal
from pathlib import Path
from typing import Any, ClassVar

import pytest
from tamtree_engine import (
    TQ_DEFAULT,
    EngineSettings,
    FileObjectStore,
    InMemoryFlowProvider,
    InMemoryObjectStore,
    ObjectStore,
    PipelineWorkflow,
    RunInput,
    RuntimeContext,
    StepRecord,
    UsageTotals,
    WorkspaceObjectStore,
    nested_trigger_input_key,
    step_output_key,
)
from tamtree_engine.lifecycle import RunLifecycleStatus, validate_transition
from tamtree_engine.temporal import create_worker
from tamtree_nodes.utility import LoopNode, SubworkflowTriggerNode
from tamtree_sdk import ExecutionContext, FlowDefinition, Item, NodeManifest, PluginRegistry
from tamtree_sdk.groups import GROUP_NODES
from temporalio.client import Client, WorkflowFailureError
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment

from .poll_store_stubs import PollStoreStubs

# -- doubles ----------------------------------------------------------------


class RecordingRunStore(PollStoreStubs):
    """RunStore double: records steps/transitions, trips `budget_exceeded` at
    `limit` (None = unlimited)."""

    def __init__(self, limit: Decimal | None = None) -> None:
        self.limit = limit
        self.status: RunLifecycleStatus = "queued"
        self.transitions: list[RunLifecycleStatus] = []
        self.steps: list[StepRecord] = []

    def _spent(self) -> Decimal:
        return sum(
            (record.cost_usd for record in self.steps if record.status != "running"),
            Decimal(0),
        )

    async def transition_run(
        self,
        workspace_id: str,
        run_id: str,
        status: RunLifecycleStatus,
        *,
        error: dict[str, str] | None = None,
    ) -> None:
        if validate_transition(self.status, status):
            self.status = status
            self.transitions.append(status)

    async def record_step(self, record: StepRecord) -> None:
        self.steps.append(record)

    async def budget_exceeded(self, workspace_id: str) -> bool:
        return self.limit is not None and self._spent() >= self.limit

    async def usage_totals(self, workspace_id: str, run_id: str) -> UsageTotals:
        return UsageTotals(total_cost_usd=self._spent(), tokens_in=0, tokens_out=0)

    async def clear_conversation(
        self, workspace_id: str, conversation_id: str, *, workflow_id: str
    ) -> None:
        return None

    async def create_triggered_run(
        self,
        workspace_id: str,
        flow_id: str,
        trigger_type: str,
        *,
        idempotency_key: str,
        trigger_id: str | None = None,
    ) -> None:
        return None

    async def create_error_run(
        self, workspace_id: str, flow_id: str, *, failed_run_id: str, idempotency_key: str
    ) -> None:
        return None


def _manifest(name: str) -> NodeManifest:
    return NodeManifest.model_validate(
        {
            "name": name,
            "display_name": name,
            "description": "test node",
            "category": "test",
            "kind": "action",
            "inputs": [{"name": "main"}],
            "outputs": [{"name": "main"}],
            "params": [],
        }
    )


class SourceNode:
    """Parent-side source: emits `count` items, `{"n": 0..count-1}`."""

    count: ClassVar[int] = 5
    manifest: ClassVar[NodeManifest] = _manifest("test.source")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {
            "main": [
                Item.model_validate({"json": {"n": index}}) for index in range(SourceNode.count)
            ]
        }


class BumpNode:
    """Body-side worker: `n` doubled, and a `count` that climbs by one each
    pass — the loop-carried value a `while` condition watches."""

    manifest: ClassVar[NodeManifest] = _manifest("test.bump")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {
            "main": [
                Item.model_validate(
                    {
                        "json": {
                            "n": item.json_.get("n", 0) * 2,
                            "count": item.json_.get("count", 0) + 1,
                        }
                    }
                )
                for item in ctx.input_items()
            ]
        }


class ExplodeNode:
    """Body-side worker that fails on the batches named in `fail_on`."""

    fail_on: ClassVar[set[int]] = set()
    manifest: ClassVar[NodeManifest] = _manifest("test.explode")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        items = ctx.input_items()
        if items and items[0].json_.get("n") in ExplodeNode.fail_on:
            raise RuntimeError(f"item {items[0].json_['n']} is poison")
        return {"main": items}


class ProbeNode:
    received: ClassVar[dict[str, list[Item]]] = {}
    manifest: ClassVar[NodeManifest] = _manifest("test.probe")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        ProbeNode.received[ctx.node_id] = ctx.input_items()
        return {"main": ctx.input_items()}


def _parent_flow(
    *,
    params: dict[str, Any] | None = None,
    on_error: str = "stop",
    variables: list[dict[str, Any]] | None = None,
    failed_probe: bool = False,
) -> FlowDefinition:
    nodes: list[dict[str, Any]] = [
        {"id": "src", "type": "test.source", "position": (0.0, 0.0)},
        {
            "id": "lp",
            "type": "tamtree.loop",
            "position": (1.0, 0.0),
            "params": {"flow_id": "flow-body"} | (params or {}),
            "settings": {"on_error": on_error},
        },
        {"id": "p", "type": "test.probe", "position": (2.0, 0.0)},
    ]
    connections: list[dict[str, Any]] = [
        {"from_node": "src", "from_port": "main", "to_node": "lp", "to_port": "main"},
        {"from_node": "lp", "from_port": "main", "to_node": "p", "to_port": "main"},
    ]
    order = ["src", "lp", "p"]
    if failed_probe:
        nodes.append({"id": "f", "type": "test.probe", "position": (2.0, 1.0)})
        connections.append(
            {"from_node": "lp", "from_port": "failed", "to_node": "f", "to_port": "main"}
        )
        order.append("f")
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": nodes,
            "connections": connections,
            "nodes_in_order": order,
            "variables": variables or [],
        }
    )


def _body_flow(*, worker: str = "test.bump", schema: Any = None) -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [
                {
                    "id": "t",
                    "type": "tamtree.subworkflow_trigger",
                    "position": (0.0, 0.0),
                    "params": {"input_schema": schema} if schema is not None else {},
                },
                {"id": "w", "type": worker, "position": (1.0, 0.0)},
            ],
            "connections": [
                {"from_node": "t", "from_port": "main", "to_node": "w", "to_port": "main"}
            ],
            "nodes_in_order": ["t", "w"],
        }
    )


def _nested_loop_flow(body_id: str) -> FlowDefinition:
    """A body that is itself a loop over `body_id` — used to walk the depth
    guard down until it refuses."""
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [
                {"id": "t", "type": "tamtree.subworkflow_trigger", "position": (0.0, 0.0)},
                {
                    "id": "lp",
                    "type": "tamtree.loop",
                    "position": (1.0, 0.0),
                    "params": {"flow_id": body_id},
                    "settings": {"on_error": "continue"},
                },
            ],
            "connections": [
                {"from_node": "t", "from_port": "main", "to_node": "lp", "to_port": "main"}
            ],
            "nodes_in_order": ["t", "lp"],
        }
    )


def _registry() -> PluginRegistry:
    registry = PluginRegistry()
    impls = (
        SourceNode(),
        BumpNode(),
        ExplodeNode(),
        ProbeNode(),
        LoopNode(),
        SubworkflowTriggerNode(),
    )
    for impl in impls:
        registry.register(GROUP_NODES, impl.manifest.name, impl, plugin="test-plugin")
    return registry


def _ctx(
    flows: dict[tuple[str, int], FlowDefinition],
    runs: RecordingRunStore,
    store: ObjectStore,
) -> RuntimeContext:
    return RuntimeContext(
        registry=_registry(),
        settings=EngineSettings(),
        object_store=store,
        flows=InMemoryFlowProvider(flows),
        runs=runs,
    )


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


@pytest.fixture(autouse=True)
def _reset() -> Iterator[None]:
    ProbeNode.received.clear()
    ExplodeNode.fail_on = set()
    SourceNode.count = 5
    yield


async def _run(
    client: Client,
    flows: dict[tuple[str, int], FlowDefinition],
    *,
    run_id: str,
    runs: RecordingRunStore | None = None,
    store: ObjectStore | None = None,
    step_prefix: str = "",
) -> tuple[Any, RecordingRunStore, ObjectStore]:
    runs = runs or RecordingRunStore()
    store = store or InMemoryObjectStore()
    ctx = _ctx(flows, runs, store)
    run = RunInput(
        run_id=run_id,
        flow_id="flow-parent",
        flow_version=1,
        workspace_id="ws-1",
        step_prefix=step_prefix,
    )
    async with create_worker(client, ctx, TQ_DEFAULT):
        output = await client.execute_workflow(
            PipelineWorkflow.run, run, id=f"wf-{run_id}", task_queue=TQ_DEFAULT
        )
    return output, runs, store


def _passes(runs: RecordingRunStore, node_id: str = "lp") -> list[str]:
    """The pass prefixes a loop actually ran, in order — read off the step
    records its children left behind under `{node}:{k}.`."""
    return sorted(
        {
            record.node_id.split(".")[0]
            for record in runs.steps
            if record.node_id.startswith(f"{node_id}:")
        },
        key=lambda prefix: int(prefix.rsplit(":", 1)[1]),
    )


# -- for_each ---------------------------------------------------------------


async def test_for_each_runs_one_pass_per_item_and_concatenates(client: Client) -> None:
    output, runs, store = await _run(
        client,
        {("flow-parent", 1): _parent_flow(), ("flow-body", 1): _body_flow()},
        run_id="run-fe1",
    )
    assert output.status == "succeeded"
    # Five items, batch 1 -> five children, each under its own `lp:{k}.` prefix.
    assert _passes(runs) == [f"lp:{k}" for k in range(5)]
    # The loop's own output is every pass's items, in iteration order.
    assert [item.json_["n"] for item in ProbeNode.received["p"]] == [0, 2, 4, 6, 8]
    doc = await store.get_json(step_output_key("ws-1", "run-fe1", "lp"))
    assert doc is not None and doc["failed"] == []
    # One step record stands for the whole loop, not one per pass.
    assert [record.node_id for record in runs.steps].count("lp") == 1


async def test_for_each_batches_items(client: Client) -> None:
    output, runs, _ = await _run(
        client,
        {
            ("flow-parent", 1): _parent_flow(params={"batch_size": 2}),
            ("flow-body", 1): _body_flow(),
        },
        run_id="run-fe2",
    )
    assert output.status == "succeeded"
    # 5 items at 2 per pass -> 3 passes (2/2/1), and every item still came out.
    assert _passes(runs) == [f"lp:{k}" for k in range(3)]
    assert [item.json_["n"] for item in ProbeNode.received["p"]] == [0, 2, 4, 6, 8]


async def test_zero_input_items_runs_no_passes_and_prunes_downstream(client: Client) -> None:
    SourceNode.count = 0
    output, runs, _ = await _run(
        client,
        {("flow-parent", 1): _parent_flow(), ("flow-body", 1): _body_flow()},
        run_id="run-fe0",
    )
    assert output.status == "succeeded"
    assert not any(record.node_id.startswith("lp:") for record in runs.steps)
    assert "p" not in ProbeNode.received  # nothing on "main" -> the probe pruned


async def test_a_failed_pass_skips_to_the_failed_port(client: Client) -> None:
    ExplodeNode.fail_on = {2}
    output, _, store = await _run(
        client,
        {
            ("flow-parent", 1): _parent_flow(params={"on_item_error": "skip"}, failed_probe=True),
            ("flow-body", 1): _body_flow(worker="test.explode"),
        },
        run_id="run-fes",
    )
    assert output.status == "succeeded"
    # The other four passes came through untouched, in order.
    assert [item.json_["n"] for item in ProbeNode.received["p"]] == [0, 1, 3, 4]
    # The bad batch landed on `failed`, naming its pass and carrying its items.
    (failed,) = ProbeNode.received["f"]
    assert failed.json_["iteration"] == 2
    assert failed.json_["items"] == [{"n": 2}]
    assert "poison" in failed.json_["error"]
    doc = await store.get_json(step_output_key("ws-1", "run-fes", "lp"))
    assert doc is not None and len(doc["failed"]) == 1


async def test_a_failed_pass_stops_the_run_by_default(client: Client) -> None:
    ExplodeNode.fail_on = {2}
    runs = RecordingRunStore()
    with pytest.raises(WorkflowFailureError) as excinfo:
        await _run(
            client,
            {
                ("flow-parent", 1): _parent_flow(),
                ("flow-body", 1): _body_flow(worker="test.explode"),
            },
            run_id="run-fex",
            runs=runs,
        )
    assert "poison" in str(excinfo.value.cause)
    assert runs.transitions[-1] == "failed"
    assert "p" not in ProbeNode.received


async def test_for_each_refuses_a_list_it_cannot_finish_before_any_pass_runs(
    client: Client,
) -> None:
    """The data-loss edge: a list longer than the cap used to be cut short silently.

    Ten items at one per pass needs ten passes; three are allowed. Before, the
    loop ran three, dropped the other seven and reported **succeeded** — a green
    run over a third of the work. The count is known before pass 0 (the staging
    activity loads the list to slice it), so this is a refusal with nothing
    half-run, not a failure discovered a third of the way in.
    """
    SourceNode.count = 10
    runs = RecordingRunStore()
    with pytest.raises(WorkflowFailureError) as excinfo:
        await _run(
            client,
            {
                ("flow-parent", 1): _parent_flow(params={"max_iterations": 3}),
                ("flow-body", 1): _body_flow(),
            },
            run_id="run-fecap",
            runs=runs,
        )
    message = str(excinfo.value.cause)
    assert "'lp'" in message
    assert "10 items" in message and "10 passes" in message and "only 3" in message
    # The whole point: it refused *before* doing a third of the work.
    assert not any(record.node_id.startswith("lp:") for record in runs.steps)


async def test_for_each_can_deliberately_process_just_the_first_passes(client: Client) -> None:
    """`continue` keeps the old truncating behaviour — now as an opt-in.

    Same ten-item list and three-pass cap as above. Saying so explicitly is a
    legitimate "just the first few" pattern; the defect was only ever that it
    was the unannounced default.
    """
    SourceNode.count = 10
    output, runs, _ = await _run(
        client,
        {
            ("flow-parent", 1): _parent_flow(
                params={"max_iterations": 3, "on_max_iterations": "continue"}
            ),
            ("flow-body", 1): _body_flow(),
        },
        run_id="run-fecont",
    )
    assert output.status == "succeeded"
    assert _passes(runs) == ["lp:0", "lp:1", "lp:2"]
    assert [item.json_["n"] for item in ProbeNode.received["p"]] == [0, 2, 4]


async def test_a_contract_violation_can_be_skipped_like_any_other_bad_item(
    client: Client,
) -> None:
    """A malformed item is bad data, and `skip` is what an author says about it.

    The batch never matches the body's `input_schema`, so no child starts — but
    under `skip` that now bounces to the `failed` port per pass instead of
    ending the run, which is what one bad row in a thousand deserves. The
    default (`stop`) still fails, pinned by
    `test_a_contract_violation_fails_without_starting_a_child` above.
    """
    schema = {
        "type": "object",
        "required": ["missing"],
        "properties": {"missing": {"type": "string"}},
    }
    runs = RecordingRunStore()
    output, _, store = await _run(
        client,
        {
            ("flow-parent", 1): _parent_flow(params={"on_item_error": "skip"}, failed_probe=True),
            ("flow-body", 1): _body_flow(schema=schema),
        },
        run_id="run-lpvs",
        runs=runs,
    )
    assert output.status == "succeeded"
    # Every pass was refused, so nothing reached "main" and no child ever ran.
    assert "p" not in ProbeNode.received
    assert not any(record.node_id.startswith("lp:") for record in runs.steps)
    # All five land on `failed`, each naming its pass and its offending items.
    failed = ProbeNode.received["f"]
    assert [item.json_["iteration"] for item in failed] == [0, 1, 2, 3, 4]
    assert all("expected input" in item.json_["error"] for item in failed)
    doc = await store.get_json(step_output_key("ws-1", "run-lpvs", "lp"))
    assert doc is not None and len(doc["failed"]) == 5


async def test_a_stopped_loop_keeps_the_passes_that_already_succeeded(client: Client) -> None:
    """Item 3 of 5 fails under `stop`: the run fails, the first two survive.

    Returning straight out used to skip `finalize_loop_output` entirely, so the
    work that *had* completed left no output doc at all — "it failed" with no
    answer to "how far did it get?". The run still fails; the difference is that
    the operator can now see two passes finished and which one broke.
    """
    ExplodeNode.fail_on = {2}
    runs = RecordingRunStore()
    store = InMemoryObjectStore()
    with pytest.raises(WorkflowFailureError) as excinfo:
        await _run(
            client,
            {
                ("flow-parent", 1): _parent_flow(),
                ("flow-body", 1): _body_flow(worker="test.explode"),
            },
            run_id="run-fepartial",
            runs=runs,
            store=store,
        )
    assert "poison" in str(excinfo.value.cause)
    assert runs.transitions[-1] == "failed"
    # Downstream still never runs — a failed step does not emit.
    assert "p" not in ProbeNode.received
    # But the two completed passes are on the loop's output doc.
    doc = await store.get_json(step_output_key("ws-1", "run-fepartial", "lp"))
    assert doc is not None
    assert [raw["json"]["n"] for raw in doc["main"]] == [0, 1]


async def test_a_failed_pass_routes_on_error_continue(client: Client) -> None:
    ExplodeNode.fail_on = {0}
    output, _, _ = await _run(
        client,
        {
            ("flow-parent", 1): _parent_flow(on_error="continue"),
            ("flow-body", 1): _body_flow(worker="test.explode"),
        },
        run_id="run-fec",
    )
    assert output.status == "succeeded"
    (item,) = ProbeNode.received["p"]
    assert item.json_["error"]["code"] == "LOOP_ERROR"


# -- while ------------------------------------------------------------------


async def test_while_repeats_until_the_condition_goes_false(client: Client) -> None:
    SourceNode.count = 1
    output, runs, _ = await _run(
        client,
        {
            ("flow-parent", 1): _parent_flow(
                params={"mode": "while", "condition": "{{ $json['count'] < 3 }}"}
            ),
            ("flow-body", 1): _body_flow(),
        },
        run_id="run-wh1",
    )
    assert output.status == "succeeded"
    # `count` climbs 1, 2, 3 — the third pass makes the condition false.
    assert _passes(runs) == [f"lp:{k}" for k in range(3)]
    # A while loop is a fold: only the last pass's output comes out.
    (item,) = ProbeNode.received["p"]
    assert item.json_ == {"n": 0, "count": 3}


async def test_while_is_do_while_so_the_body_always_runs_once(client: Client) -> None:
    SourceNode.count = 1
    output, runs, _ = await _run(
        client,
        {
            ("flow-parent", 1): _parent_flow(params={"mode": "while", "condition": "{{ False }}"}),
            ("flow-body", 1): _body_flow(),
        },
        run_id="run-wh0",
    )
    assert output.status == "succeeded"
    assert _passes(runs) == ["lp:0"]


async def test_while_condition_reads_the_runs_variables(client: Client) -> None:
    SourceNode.count = 1
    output, runs, _ = await _run(
        client,
        {
            ("flow-parent", 1): _parent_flow(
                params={"mode": "while", "condition": "{{ $json['count'] < $vars['rounds'] }}"},
                variables=[{"name": "rounds", "type": "number", "default": 2}],
            ),
            ("flow-body", 1): _body_flow(),
        },
        run_id="run-whv",
    )
    assert output.status == "succeeded"
    assert _passes(runs) == ["lp:0", "lp:1"]


async def test_hitting_the_cap_fails_by_default(client: Client) -> None:
    SourceNode.count = 1
    runs = RecordingRunStore()
    with pytest.raises(WorkflowFailureError) as excinfo:
        await _run(
            client,
            {
                ("flow-parent", 1): _parent_flow(
                    params={
                        "mode": "while",
                        "condition": "{{ True }}",
                        "max_iterations": 2,
                    }
                ),
                ("flow-body", 1): _body_flow(),
            },
            run_id="run-whc",
            runs=runs,
        )
    assert "'lp'" in str(excinfo.value.cause)
    assert "without its condition becoming false" in str(excinfo.value.cause)
    assert runs.transitions[-1] == "failed"


async def test_hitting_the_cap_can_carry_on_with_the_last_output(client: Client) -> None:
    SourceNode.count = 1
    output, _, _ = await _run(
        client,
        {
            ("flow-parent", 1): _parent_flow(
                params={
                    "mode": "while",
                    "condition": "{{ True }}",
                    "max_iterations": 2,
                    "on_max_iterations": "continue",
                }
            ),
            ("flow-body", 1): _body_flow(),
        },
        run_id="run-whk",
    )
    assert output.status == "succeeded"
    (item,) = ProbeNode.received["p"]
    assert item.json_["count"] == 2  # the second pass's output, emitted as-is


async def test_an_unreadable_condition_fails_the_run(client: Client) -> None:
    SourceNode.count = 1
    with pytest.raises(WorkflowFailureError) as excinfo:
        await _run(
            client,
            {
                ("flow-parent", 1): _parent_flow(
                    # The dotted form the evaluator has never supported.
                    params={"mode": "while", "condition": "{{ $json.count < 3 }}"}
                ),
                ("flow-body", 1): _body_flow(),
            },
            run_id="run-whe",
        )
    assert "could not be read" in str(excinfo.value.cause)


# -- guards -----------------------------------------------------------------


async def test_a_contract_violation_fails_without_starting_a_child(client: Client) -> None:
    schema = {
        "type": "object",
        "required": ["missing"],
        "properties": {"missing": {"type": "string"}},
    }
    runs = RecordingRunStore()
    with pytest.raises(WorkflowFailureError) as excinfo:
        await _run(
            client,
            {
                ("flow-parent", 1): _parent_flow(),
                ("flow-body", 1): _body_flow(schema=schema),
            },
            run_id="run-lpv",
            runs=runs,
        )
    assert "expected input" in str(excinfo.value.cause)
    assert not any(record.node_id.startswith("lp:") for record in runs.steps)


async def test_a_loop_runs_against_the_real_file_backed_store(
    client: Client, tmp_path: Path
) -> None:
    """Every other test here runs on `InMemoryObjectStore`, which validates no
    keys at all — so the `{node}:{k}` pass id sailed through the suite while
    breaking *every* Loop node in a real deployment: `FileObjectStore`,
    `S3ObjectStore` and the `WorkspaceObjectStore` tenant fence all enforce a
    per-segment charset that omitted `:`, and the first pass died staging its
    trigger doc. Run one loop through the real backend *behind the fence* so
    that can't ship again."""
    store = WorkspaceObjectStore(FileObjectStore(tmp_path / "objects"), "ws-1")
    output, runs, _ = await _run(
        client,
        {("flow-parent", 1): _parent_flow(), ("flow-body", 1): _body_flow()},
        run_id="run-fs1",
        store=store,
    )
    assert output.status == "succeeded"
    assert _passes(runs) == [f"lp:{k}" for k in range(5)]
    assert [item.json_["n"] for item in ProbeNode.received["p"]] == [0, 2, 4, 6, 8]
    # The colon-bearing keys really are on disk, readable back through the fence.
    assert await store.get_json(step_output_key("ws-1", "run-fs1", "lp:0")) is not None
    assert await store.get_json(nested_trigger_input_key("ws-1", "run-fs1", "lp:0.")) is not None


async def test_a_loop_charges_one_nesting_level_however_many_passes(client: Client) -> None:
    """D-L5: the `:{k}` marker is a colon, so the depth guard — which counts
    dots — sees one level per loop, not one per pass. Three loops deep is the
    limit; the fourth refuses."""
    output, _, store = await _run(
        client,
        {
            ("flow-parent", 1): _parent_flow(on_error="continue"),
            ("flow-body", 1): _nested_loop_flow("flow-body-2"),
            ("flow-body-2", 1): _nested_loop_flow("flow-body-3"),
            ("flow-body-3", 1): _body_flow(),
        },
        run_id="run-lpd",
    )
    assert output.status == "succeeded"
    # Two loops nested inside the outer one still ran: prefixes stayed at one
    # dot per level, and the innermost body did its work.
    assert await store.get_json(step_output_key("ws-1", "run-lpd", "lp:0.lp:0.lp:0.w")) is not None


async def test_the_depth_guard_refuses_a_loop_too_deep(client: Client) -> None:
    output, _, store = await _run(
        client,
        {("flow-parent", 1): _parent_flow(on_error="continue"), ("flow-body", 1): _body_flow()},
        run_id="run-lpx",
        step_prefix="a.b.c.",
    )
    assert output.status == "succeeded"  # nested + continue: the parent decides
    doc = await store.get_json(step_output_key("ws-1", "run-lpx", "a.b.c.lp"))
    assert doc is not None
    (raw,) = doc["main"]
    assert "max nesting depth" in raw["json"]["error"]["message"]
