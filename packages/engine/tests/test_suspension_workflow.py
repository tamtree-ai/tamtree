"""§17.13 step suspension through the real workflow (cloud-functions F2.2).

Time-skipping workflow tests: a node prepares a resume token and suspends,
`PipelineWorkflow` waits without holding an activity, and the step finishes
through `finish_node` (callback) or `poll_node` (poll). The resume route is
played by the test — it stores the body where the route would and sends
`resume_step` — because the route itself is F2.3.
"""

import asyncio
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, ClassVar

import pytest
from tamtree_engine import (
    TQ_DEFAULT,
    EngineSettings,
    InMemoryFlowProvider,
    InMemoryObjectStore,
    InMemoryResumeTokenStore,
    PipelineWorkflow,
    RunInput,
    RuntimeContext,
    StepRecord,
    UsageTotals,
    step_output_key,
)
from tamtree_engine.lifecycle import RunLifecycleStatus, validate_transition
from tamtree_engine.models import ResumeSignal
from tamtree_engine.suspension import next_poll_interval, resume_event_key, resume_event_to_doc
from tamtree_engine.temporal import create_worker
from tamtree_kernel import FlowDefinition, PluginRegistry
from tamtree_kernel.events import RunEvent, StepWaitingEvent
from tamtree_plugin_sdk import (
    CallbackWait,
    ExecutionContext,
    Item,
    NodeManifest,
    PollOutcome,
    PollWait,
    ResumeEvent,
    StepExecutionError,
)
from tamtree_plugin_sdk.groups import GROUP_NODES
from temporalio.client import Client, WorkflowFailureError, WorkflowHandle
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.exceptions import CancelledError
from temporalio.testing import WorkflowEnvironment

from .poll_store_stubs import PollStoreStubs

WS = "ws-1"


class RecordingRunStore(PollStoreStubs):
    def __init__(self) -> None:
        self.status: RunLifecycleStatus = "queued"
        self.transitions: list[RunLifecycleStatus] = []
        self.steps: list[StepRecord] = []

    async def transition_run(
        self,
        workspace_id: str,
        run_id: str,
        status: RunLifecycleStatus,
        *,
        error: dict[str, str] | None = None,
        output_ref: str | None = None,
    ) -> None:
        if validate_transition(self.status, status):
            self.status = status
            self.transitions.append(status)

    async def record_step(self, record: StepRecord) -> None:
        self.steps.append(record)

    async def budget_exceeded(self, workspace_id: str) -> bool:
        return False

    async def usage_totals(self, workspace_id: str, run_id: str) -> UsageTotals:
        return UsageTotals(total_cost_usd=Decimal(0), tokens_in=0, tokens_out=0)

    async def clear_conversation(
        self, workspace_id: str, conversation_id: str, *, workflow_id: str
    ) -> None:
        return None

    async def advance_conversation(
        self, workspace_id: str, conversation_id: str, *, workflow_id: str, temporal: object
    ) -> str | None:
        # Nothing ever waits in this fake's queue: an advance clears the pointer.
        await self.clear_conversation(workspace_id, conversation_id, workflow_id=workflow_id)
        return None

    async def claim_queued_reply(
        self, workspace_id: str, conversation_id: str, *, run_id: str
    ) -> None:
        return None

    async def take_message(
        self, workspace_id: str, conversation_id: str, message_id: str, *, run_id: str
    ) -> None:
        return None

    async def deliver_message(
        self, workspace_id: str, conversation_id: str, message_id: str, *, run_id: str
    ) -> bool:
        return True

    async def create_triggered_run(self, *args: Any, **kwargs: Any) -> None:
        return None

    async def create_error_run(self, *args: Any, **kwargs: Any) -> None:
        return None


class RecordingEvents:
    def __init__(self) -> None:
        self.published: list[RunEvent] = []

    async def publish(self, event: RunEvent, *, workspace_id: str) -> str:
        self.published.append(event)
        return "0-0"

    async def publish_token(self, event: Any) -> None:
        return None

    async def close_run(self, run_id: str) -> None:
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
            "params": [{"name": "max_wait_s", "label": "Max wait", "type": "number"}],
        }
    )


class SourceNode:
    manifest: ClassVar[NodeManifest] = _manifest("test.source")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": [Item(json={"n": 1})]}


class CallbackNode:
    """Suspends for a callback. `gate`, when set, holds the activity open after
    preparing — so a test can deliver the callback before the step suspends."""

    manifest: ClassVar[NodeManifest] = _manifest("test.callback")
    gate: ClassVar[asyncio.Event | None] = None
    resumes: ClassVar[list[dict[str, Any]]] = []
    fail_resumes: ClassVar[int] = 0

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        handle = await ctx.prepare_resume(max_wait_s=float(ctx.param("max_wait_s") or 3600))
        if CallbackNode.gate is not None:
            await CallbackNode.gate.wait()
        ctx.suspend(CallbackWait(handle=handle), state={"job": f"job-{len(ctx.input_items())}"})

    async def resume(self, ctx: ExecutionContext, event: ResumeEvent) -> dict[str, list[Item]]:
        CallbackNode.resumes.append({"state": ctx.state(), "body": event.body.decode()})
        if CallbackNode.fail_resumes > 0:
            CallbackNode.fail_resumes -= 1
            raise StepExecutionError("the function reported a failure")
        return {"main": [Item(json={"body": event.body.decode(), **ctx.state()})]}


class PollNode:
    manifest: ClassVar[NodeManifest] = _manifest("test.poll")
    ticks: ClassVar[int] = 0
    done_after: ClassVar[int] = 3

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        ctx.suspend(PollWait(first_after_s=5, max_wait_s=3600), state={"status_url": "s/1"})

    async def poll(self, ctx: ExecutionContext) -> PollOutcome:
        PollNode.ticks += 1
        if PollNode.ticks < PollNode.done_after:
            return PollOutcome(done=False, retry_after_s=20)
        return PollOutcome(done=True, output={"main": [Item(json={"ticks": PollNode.ticks})]})


class NoResumeNode:
    manifest: ClassVar[NodeManifest] = _manifest("test.no_resume")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        handle = await ctx.prepare_resume(max_wait_s=60)
        ctx.suspend(CallbackWait(handle=handle), state={})


class TaskGroupNode:
    manifest: ClassVar[NodeManifest] = _manifest("test.task_group")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        handle = await ctx.prepare_resume(max_wait_s=60)

        async def one() -> None:
            ctx.suspend(CallbackWait(handle=handle), state={})

        async with asyncio.TaskGroup() as group:
            group.create_task(one())
        return {"main": []}

    async def resume(self, ctx: ExecutionContext, event: ResumeEvent) -> dict[str, list[Item]]:
        return {"main": []}


def _registry() -> PluginRegistry:
    registry = PluginRegistry()
    for impl in (SourceNode(), CallbackNode(), PollNode(), NoResumeNode(), TaskGroupNode()):
        registry.register(GROUP_NODES, impl.manifest.name, impl, plugin="test-plugin")
    return registry


def _flow(
    node_type: str, *, params: dict[str, Any] | None = None, **settings: Any
) -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [
                {"id": "src", "type": "test.source", "position": (0.0, 0.0)},
                {
                    "id": "fn",
                    "type": node_type,
                    "position": (1.0, 0.0),
                    "params": params or {},
                    "settings": settings,
                },
            ],
            "connections": [
                {"from_node": "src", "from_port": "main", "to_node": "fn", "to_port": "main"}
            ],
            "nodes_in_order": ["src", "fn"],
        }
    )


class _Run:
    def __init__(self, flow: FlowDefinition) -> None:
        self.runs = RecordingRunStore()
        self.store = InMemoryObjectStore()
        self.events = RecordingEvents()
        self.tokens = InMemoryResumeTokenStore(base_url="https://tamtree.test")
        self.ctx = RuntimeContext(
            registry=_registry(),
            settings=EngineSettings(),
            object_store=self.store,
            flows=InMemoryFlowProvider({("flow-1", 1): flow}),
            runs=self.runs,
            events=self.events,
            resume_tokens=self.tokens,
        )

    def token_ids(self) -> list[str]:
        return list(self.tokens.records)

    async def until(self, predicate: Any, what: str) -> None:
        for _ in range(400):
            if predicate():
                return
            await asyncio.sleep(0.025)
        raise AssertionError(f"timed out waiting until {what}")

    async def deliver(
        self, handle: WorkflowHandle[Any, Any], run_id: str, token_id: str, body: bytes
    ) -> None:
        """What the resume route does (§5.6 steps 5-6): store, spend, signal."""
        key = resume_event_key(WS, run_id, token_id)
        await self.store.put_json(
            key, resume_event_to_doc(ResumeEvent(body=body, received_at=datetime.now(UTC)))
        )
        record = self.tokens.records[token_id]
        self.tokens.records[token_id] = record.model_copy(
            update={"status": "spent", "event_ref": key}
        )
        await handle.signal(
            PipelineWorkflow.resume_step, ResumeSignal(token_id=token_id, event_ref=key)
        )


def _run_input(run_id: str) -> RunInput:
    return RunInput(run_id=run_id, flow_id="flow-1", flow_version=1, workspace_id=WS)


@pytest.fixture
async def client() -> AsyncIterator[Client]:
    """A fresh time-skipping environment per test. These tests deliver
    callbacks while a step waits, which only works while time stands still;
    in a shared environment a wait skipped by an earlier test (a timeout, a
    poll schedule) left time unlocked for the ones after it — reproducibly in
    the full suite — and they raced a skipped hour instead."""
    environment = await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    )
    try:
        yield environment.client
    finally:
        await environment.shutdown()


@pytest.fixture(autouse=True)
def _reset() -> Iterator[None]:
    CallbackNode.gate = None
    CallbackNode.resumes = []
    CallbackNode.fail_resumes = 0
    PollNode.ticks = 0
    PollNode.done_after = 3
    yield


async def _start(client: Client, run_id: str) -> WorkflowHandle[Any, Any]:
    return await client.start_workflow(
        PipelineWorkflow.run, _run_input(run_id), id=f"run-{run_id}", task_queue=TQ_DEFAULT
    )


async def _output(doubles: _Run, run_id: str) -> Any:
    return await doubles.store.get_json(step_output_key(WS, run_id, "fn"))


async def test_a_callback_after_the_step_suspended_finishes_it(client: Client) -> None:
    doubles = _Run(_flow("test.callback"))
    async with create_worker(client, doubles.ctx, TQ_DEFAULT):
        handle = await _start(client, "s-cb")
        await doubles.until(
            lambda: any(r.status == "suspended" for r in doubles.tokens.records.values()),
            "the step suspended",
        )
        [token_id] = doubles.token_ids()
        record = doubles.tokens.records[token_id]
        assert record.workflow_id == "run-s-cb"
        assert record.state == {"job": "job-1"}
        await doubles.deliver(handle, "s-cb", token_id, b"hello")
        output = await handle.result()

    assert output.status == "succeeded"
    assert (await _output(doubles, "s-cb"))["main"][0]["json"] == {"body": "hello", "job": "job-1"}
    waiting = [e for e in doubles.events.published if isinstance(e, StepWaitingEvent)]
    assert [(e.step_id, e.kind) for e in waiting] == [("fn", "callback")]
    fn_rows = [s for s in doubles.runs.steps if s.node_id == "fn"]
    assert [s.status for s in fn_rows] == ["running", "succeeded"]
    assert {s.attempt for s in fn_rows} == {1}


async def test_a_callback_that_beats_the_activity_is_not_lost(client: Client) -> None:
    # The function can answer before `invoke` returns. The token already names
    # its workflow (R5), and the workflow keeps a signal it is not yet waiting on.
    CallbackNode.gate = asyncio.Event()
    doubles = _Run(_flow("test.callback"))
    async with create_worker(client, doubles.ctx, TQ_DEFAULT):
        handle = await _start(client, "s-early")
        await doubles.until(lambda: doubles.token_ids(), "a token was prepared")
        [token_id] = doubles.token_ids()
        await doubles.deliver(handle, "s-early", token_id, b"early")
        CallbackNode.gate.set()
        output = await handle.result()

    assert output.status == "succeeded"
    assert CallbackNode.resumes == [{"state": {"job": "job-1"}, "body": "early"}]
    # Spent before the activity got to it, and it stays spent.
    assert doubles.tokens.records[token_id].status == "spent"


async def test_a_callback_that_never_comes_times_the_step_out(client: Client) -> None:
    doubles = _Run(_flow("test.callback", params={"max_wait_s": 3600}))
    async with create_worker(client, doubles.ctx, TQ_DEFAULT):
        handle = await _start(client, "s-timeout")
        # A failed run finalizes and returns `failed`; it does not raise.
        assert (await handle.result()).status == "failed"

    [token_id] = doubles.token_ids()
    assert doubles.tokens.records[token_id].status == "revoked"
    failed = [s for s in doubles.runs.steps if s.node_id == "fn" and s.status == "failed"]
    assert failed and failed[-1].error is not None
    assert failed[-1].error["code"] == "workflow.wait_timeout"
    assert failed[-1].error["message"] == "`fn` did not call back within 1 h."
    assert doubles.runs.transitions[-1] == "failed"


async def test_a_failed_resume_is_retried_as_a_new_attempt_with_a_new_token(
    client: Client,
) -> None:
    CallbackNode.fail_resumes = 1
    doubles = _Run(_flow("test.callback", retry_on_fail=True, max_retries=1))
    async with create_worker(client, doubles.ctx, TQ_DEFAULT):
        handle = await _start(client, "s-retry")
        await doubles.until(
            lambda: any(r.status == "suspended" for r in doubles.tokens.records.values()),
            "attempt 1 suspended",
        )
        [first] = doubles.token_ids()
        await doubles.deliver(handle, "s-retry", first, b"one")
        await doubles.until(
            lambda: (
                len(doubles.token_ids()) == 2
                and doubles.tokens.records[doubles.token_ids()[1]].status == "suspended"
            ),
            "attempt 2 suspended",
        )
        second = doubles.token_ids()[1]
        await doubles.deliver(handle, "s-retry", second, b"two")
        output = await handle.result()

    assert output.status == "succeeded"
    assert [doubles.tokens.records[t].attempt for t in (first, second)] == [1, 2]
    # One failed resume, one good one; `finish_node` did not retry the
    # deterministic failure on its own.
    assert [r["body"] for r in CallbackNode.resumes] == ["one", "two"]
    succeeded = [s for s in doubles.runs.steps if s.node_id == "fn" and s.status == "succeeded"]
    assert [s.attempt for s in succeeded] == [2]


async def test_a_failed_resume_with_no_retries_left_fails_the_step(client: Client) -> None:
    CallbackNode.fail_resumes = 5
    doubles = _Run(_flow("test.callback"))
    async with create_worker(client, doubles.ctx, TQ_DEFAULT):
        handle = await _start(client, "s-noretry")
        await doubles.until(
            lambda: any(r.status == "suspended" for r in doubles.tokens.records.values()),
            "the step suspended",
        )
        await doubles.deliver(handle, "s-noretry", doubles.token_ids()[0], b"x")
        assert (await handle.result()).status == "failed"
    assert len(CallbackNode.resumes) == 1
    assert len(doubles.token_ids()) == 1


async def test_cancelling_a_waiting_run_revokes_its_token(client: Client) -> None:
    doubles = _Run(_flow("test.callback"))
    async with create_worker(client, doubles.ctx, TQ_DEFAULT):
        handle = await _start(client, "s-cancel")
        await doubles.until(
            lambda: any(r.status == "suspended" for r in doubles.tokens.records.values()),
            "the step suspended",
        )
        await handle.cancel()
        with pytest.raises(WorkflowFailureError) as excinfo:
            await handle.result()
        assert isinstance(excinfo.value.cause, CancelledError)
    [token_id] = doubles.token_ids()
    assert doubles.tokens.records[token_id].status == "revoked"
    assert doubles.runs.transitions[-1] == "cancelled"


async def test_a_poll_step_ticks_until_done(client: Client) -> None:
    doubles = _Run(_flow("test.poll"))
    async with create_worker(client, doubles.ctx, TQ_DEFAULT):
        output = await client.execute_workflow(
            PipelineWorkflow.run, _run_input("s-poll"), id="run-s-poll", task_queue=TQ_DEFAULT
        )
    assert output.status == "succeeded"
    assert PollNode.ticks == 3
    assert (await _output(doubles, "s-poll"))["main"][0]["json"] == {"ticks": 3}
    assert doubles.token_ids() == []  # a poll wait needs no token


async def test_a_suspend_without_resume_fails_the_step_as_the_plugins_fault(
    client: Client,
) -> None:
    doubles = _Run(_flow("test.no_resume"))
    async with create_worker(client, doubles.ctx, TQ_DEFAULT):
        output = await client.execute_workflow(
            PipelineWorkflow.run, _run_input("s-nores"), id="run-s-nores", task_queue=TQ_DEFAULT
        )
        assert output.status == "failed"
    [token_id] = doubles.token_ids()
    assert doubles.tokens.records[token_id].status == "revoked"
    failed = [s for s in doubles.runs.steps if s.node_id == "fn" and s.status == "failed"]
    assert failed and "no resume method" in (failed[-1].error or {}).get("message", "")


async def test_a_suspend_inside_a_task_group_fails_rather_than_hangs(client: Client) -> None:
    doubles = _Run(_flow("test.task_group"))
    async with create_worker(client, doubles.ctx, TQ_DEFAULT):
        output = await asyncio.wait_for(
            client.execute_workflow(
                PipelineWorkflow.run, _run_input("s-tg"), id="run-s-tg", task_queue=TQ_DEFAULT
            ),
            timeout=30,
        )
        assert output.status == "failed"
    failed = [s for s in doubles.runs.steps if s.node_id == "fn" and s.status == "failed"]
    assert failed and "concurrent tasks" in (failed[-1].error or {}).get("message", "")
    [token_id] = doubles.token_ids()
    assert doubles.tokens.records[token_id].status == "revoked"


def test_the_poll_interval_grows_caps_and_honours_retry_after() -> None:
    assert next_poll_interval(5, max_wait_s=3600) == 7.5
    assert next_poll_interval(50, max_wait_s=3600) == 60  # the 60 s floor of the cap
    assert next_poll_interval(700, max_wait_s=7 * 86_400) == 604.8  # max_wait / 1000
    assert next_poll_interval(5, max_wait_s=3600, retry_after_s=30) == 30


# -- F2.4: a Wait "until a webhook is called", and $execution.resume_url ---------------


class SenderNode:
    """Stands in for the step that sends the resume URL somewhere (an email,
    a Slack message): it resolves its `url` param and remembers it."""

    manifest: ClassVar[NodeManifest] = NodeManifest.model_validate(
        {
            "name": "test.sender",
            "display_name": "sender",
            "description": "test node",
            "category": "test",
            "kind": "action",
            "inputs": [{"name": "main"}],
            "outputs": [{"name": "main"}],
            "params": [{"name": "url", "label": "URL", "type": "string"}],
        }
    )
    sent: ClassVar[list[str]] = []
    gate: ClassVar[asyncio.Event | None] = None

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        SenderNode.sent.append(str(ctx.param("url")))
        if SenderNode.gate is not None:
            await SenderNode.gate.wait()
        return {"main": ctx.input_items()}


class ProbeNode:
    manifest: ClassVar[NodeManifest] = _manifest("test.probe")
    received: ClassVar[list[dict[str, Any]]] = []

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        ProbeNode.received.extend(item.json_ for item in ctx.input_items())
        return {"main": ctx.input_items()}


def _wait_registry() -> PluginRegistry:
    from tamtree_nodes.utility import WaitNode

    registry = _registry()
    for impl in (SenderNode(), ProbeNode(), WaitNode()):
        registry.register(GROUP_NODES, impl.manifest.name, impl, plugin="test-plugin")
    return registry


def _wait_flow(
    *, sender_url: str | None = None, waits: int = 1, **wait_params: Any
) -> FlowDefinition:
    nodes: list[dict[str, Any]] = [{"id": "src", "type": "test.source", "position": (0.0, 0.0)}]
    connections: list[dict[str, Any]] = []
    head = "src"
    if sender_url is not None:
        nodes.append(
            {
                "id": "send",
                "type": "test.sender",
                "position": (1.0, 0.0),
                "params": {"url": sender_url},
            }
        )
        connections.append(
            {"from_node": "src", "from_port": "main", "to_node": "send", "to_port": "main"}
        )
        head = "send"
    for index in range(waits):
        wait_id = "approval" if index == 0 else f"approval-{index + 1}"
        nodes.append(
            {
                "id": wait_id,
                "type": "tamtree.wait",
                "position": (2.0, float(index)),
                "params": {"mode": "webhook", **wait_params},
            }
        )
        connections.append(
            {"from_node": head, "from_port": "main", "to_node": wait_id, "to_port": "main"}
        )
    nodes.append({"id": "probe", "type": "test.probe", "position": (3.0, 0.0)})
    connections.append(
        {"from_node": "approval", "from_port": "main", "to_node": "probe", "to_port": "main"}
    )
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": nodes,
            "connections": connections,
            "nodes_in_order": [node["id"] for node in nodes],
        }
    )


def _wait_run(flow: FlowDefinition) -> _Run:
    doubles = _Run(flow)
    doubles.ctx = RuntimeContext(
        registry=_wait_registry(),
        settings=EngineSettings(),
        object_store=doubles.store,
        flows=InMemoryFlowProvider({("flow-1", 1): flow}),
        runs=doubles.runs,
        events=doubles.events,
        resume_tokens=doubles.tokens,
    )
    return doubles


@pytest.fixture(autouse=True)
def _reset_wait_nodes() -> Iterator[None]:
    SenderNode.sent = []
    SenderNode.gate = None
    ProbeNode.received = []
    yield


def _waiting(doubles: _Run) -> bool:
    return any(
        r.purpose == "wait_webhook" and r.status == "suspended"
        for r in doubles.tokens.records.values()
    )


async def test_a_webhook_wait_resumes_with_the_callback_as_its_item(client: Client) -> None:
    doubles = _wait_run(_wait_flow())
    async with create_worker(client, doubles.ctx, TQ_DEFAULT):
        handle = await _start(client, "w-cb")
        await doubles.until(lambda: _waiting(doubles), "the Wait is waiting")
        [token_id] = doubles.token_ids()
        await doubles.deliver(handle, "w-cb", token_id, b'{"approved": true}')
        output = await handle.result()

    assert output.status == "succeeded"
    assert len(ProbeNode.received) == 1
    assert ProbeNode.received[0]["approved"] is True
    assert "_headers" in ProbeNode.received[0]
    rows = [s for s in doubles.runs.steps if s.node_id == "approval"]
    assert [s.status for s in rows] == ["running", "succeeded"]


async def test_resume_url_is_the_url_the_wait_waits_on(client: Client) -> None:
    doubles = _wait_run(_wait_flow(sender_url="{{ $execution.resume_url }}"))
    async with create_worker(client, doubles.ctx, TQ_DEFAULT):
        handle = await _start(client, "w-url")
        await doubles.until(lambda: _waiting(doubles), "the Wait is waiting")
        [token_id] = doubles.token_ids()  # one token, shared by both steps
        assert SenderNode.sent == [
            f"https://tamtree.test/webhook/resume/{doubles.tokens.token_for(token_id)}"
        ]
        await doubles.deliver(handle, "w-url", token_id, b"not json")
        output = await handle.result()

    assert output.status == "succeeded"
    assert ProbeNode.received[0]["body"] == "not json"


async def test_a_callback_before_the_wait_is_reached_is_kept(client: Client) -> None:
    SenderNode.gate = asyncio.Event()
    doubles = _wait_run(_wait_flow(sender_url="{{ $execution.resume_url }}"))
    async with create_worker(client, doubles.ctx, TQ_DEFAULT):
        handle = await _start(client, "w-early")
        await doubles.until(lambda: SenderNode.sent, "the URL was sent")
        [token_id] = doubles.token_ids()
        await doubles.deliver(handle, "w-early", token_id, b'{"early": 1}')
        SenderNode.gate.set()
        output = await handle.result()

    assert output.status == "succeeded"
    assert ProbeNode.received[0]["early"] == 1
    assert doubles.token_ids() == [token_id]  # the Wait found the spent token


async def test_a_webhook_wait_that_times_out_fails_by_default(client: Client) -> None:
    doubles = _wait_run(_wait_flow(max_wait_s=600))
    async with create_worker(client, doubles.ctx, TQ_DEFAULT):
        output = await (await _start(client, "w-fail")).result()
    assert output.status == "failed"
    failed = [s for s in doubles.runs.steps if s.node_id == "approval" and s.status == "failed"]
    assert failed and failed[-1].error is not None
    assert failed[-1].error["message"] == "`approval` did not call back within 10 min."
    assert ProbeNode.received == []


async def test_a_webhook_wait_set_to_continue_passes_its_items_through(client: Client) -> None:
    doubles = _wait_run(_wait_flow(max_wait_s=600, on_timeout="continue"))
    async with create_worker(client, doubles.ctx, TQ_DEFAULT):
        output = await (await _start(client, "w-cont")).result()
    assert output.status == "succeeded"
    assert ProbeNode.received == [{"n": 1}]
    [token_id] = doubles.token_ids()
    assert doubles.tokens.records[token_id].status == "revoked"
    rows = [s for s in doubles.runs.steps if s.node_id == "approval"]
    assert [s.status for s in rows] == ["running", "succeeded"]


async def test_resume_url_with_two_waits_ahead_asks_which(client: Client) -> None:
    doubles = _wait_run(_wait_flow(sender_url="{{ $execution.resume_url }}", waits=2))
    async with create_worker(client, doubles.ctx, TQ_DEFAULT):
        output = await (await _start(client, "w-two")).result()
    assert output.status == "failed"
    failed = [s for s in doubles.runs.steps if s.node_id == "send" and s.status == "failed"]
    assert failed and "resume_url_for" in (failed[-1].error or {}).get("message", "")
