"""Step Workbench 1.4/1.5: the Sent record and the side-effect guard.

Bug 1: "pretend mode" (`simulate=True`) only ever swapped *agent tool* calls for
mocks, so a pipeline's Email, HTTP or payment step really sent from an eval
case. The guard closes that at the one place every step passes through, the
step activity: in a test, a side-effecting step that is neither mocked nor
allowed live dry-runs when its node can, and is refused before it executes when
it cannot. Every step's Sent record is redacted on its way to the step row.
"""

from typing import Any, ClassVar

import pytest
from tamtree_engine import (
    EngineSettings,
    InMemoryFlowProvider,
    InMemoryObjectStore,
    NodeStepInput,
    PipelineActivities,
    RunInput,
    RuntimeContext,
    StepRecord,
    run_options_key,
)
from tamtree_engine.sent import REDACTED, redact_sent
from tamtree_kernel import FlowDefinition, PluginRegistry, StepCompleteEvent
from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest
from tamtree_plugin_sdk.groups import GROUP_NODES
from temporalio.exceptions import ApplicationError
from temporalio.testing import ActivityEnvironment


def _manifest(name: str, **overrides: Any) -> NodeManifest:
    return NodeManifest.model_validate(
        {
            "name": name,
            "display_name": name.title(),
            "description": "test",
            "category": "test",
            "kind": "action",
            "inputs": [{"name": "main"}],
            "outputs": [{"name": "main"}],
            "params": [],
        }
        | overrides
    )


class SendNode:
    """Sends something, and can dry-run: reports what it sends either way."""

    manifest: ClassVar[NodeManifest] = _manifest(
        "test.send", side_effecting=True, supports_dry_run=True
    )
    calls: ClassVar[int] = 0

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        token = (await ctx.credential("api_key"))["token"]
        ctx.report_sent(
            {
                "kind": "http",
                "method": "POST",
                "url": f"https://api.example/send?key={token}",
                "headers": {"Authorization": f"Bearer {token}", "X-Trace": "t-1"},
                "body": {"to": "ada@example.com"},
            }
        )
        if ctx.dry_run():
            return {"main": [Item.model_validate({"json": {"status": "dry_run"}})]}
        SendNode.calls += 1
        return {"main": [Item.model_validate({"json": {"status": 200}})]}


class ChargeNode:
    """Side-effecting with no dry run (a payment)."""

    manifest: ClassVar[NodeManifest] = _manifest("test.charge", side_effecting=True)
    calls: ClassVar[int] = 0

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        ChargeNode.calls += 1
        return {"main": [Item.model_validate({"json": {"charged": True}})]}


class _Runs:
    def __init__(self) -> None:
        self.records: list[StepRecord] = []

    async def transition_run(self, *args: Any, **kwargs: Any) -> None:
        return None

    async def record_step(self, record: StepRecord) -> None:
        self.records.append(record)

    async def budget_exceeded(self, workspace_id: str) -> bool:
        return False


class _Credentials:
    async def get(self, workspace_id: str, credential_id: str, *, run_id: str) -> dict[str, str]:
        return {"token": "sk-live-SECRET-123"}


def _flow(node_type: str) -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [
                {
                    "id": "step",
                    "type": node_type,
                    "position": (0.0, 0.0),
                    "credentials": {"api_key": "cred-1"},
                }
            ],
            "connections": [],
            "nodes_in_order": ["step"],
        }
    )


def _wired(node_type: str) -> tuple[PipelineActivities, _Runs, InMemoryObjectStore]:
    registry = PluginRegistry()
    for impl in (SendNode(), ChargeNode()):
        registry.register(GROUP_NODES, impl.manifest.name, impl, plugin="test-plugin")
    runs = _Runs()
    store = InMemoryObjectStore()
    ctx = RuntimeContext(
        registry=registry,
        settings=EngineSettings(),
        object_store=store,
        flows=InMemoryFlowProvider({("flow-1", 1): _flow(node_type)}),
        runs=runs,  # type: ignore[arg-type]
    )
    activities = PipelineActivities(ctx)
    activities._credential_provider = lambda: _Credentials()  # type: ignore[method-assign,assignment,return-value]
    return activities, runs, store


def _run(*, simulate: bool) -> RunInput:
    return RunInput(
        run_id="run-guard", flow_id="flow-1", flow_version=1, workspace_id="ws-1", simulate=simulate
    )


@pytest.fixture(autouse=True)
def _reset() -> None:
    SendNode.calls = 0
    ChargeNode.calls = 0


async def test_an_eval_run_dry_runs_a_send_step_and_stores_what_it_would_send() -> None:
    activities, runs, _ = _wired("test.send")
    result = await ActivityEnvironment().run(
        activities.run_node, NodeStepInput(run=_run(simulate=True), node_id="step")
    )
    assert result.status == "succeeded"
    assert SendNode.calls == 0  # nothing went out
    record = runs.records[-1]
    assert record.sent is not None
    assert record.sent["dry_run"] is True
    assert record.sent["headers"]["Authorization"] == REDACTED
    assert "SECRET" not in record.sent["url"]
    assert record.sent["headers"]["X-Trace"] == "t-1"


async def test_a_dry_run_step_says_so_on_its_step_complete_event() -> None:
    # The canvas marks a dry-run step from this flag; it comes from the guard,
    # so it is there even when the step never reports a Sent record.
    activities, _, _ = _wired("test.send")
    published: list[object] = []

    async def _capture(event: object, **_: object) -> None:
        published.append(event)

    activities._publish = _capture  # type: ignore[method-assign]
    await ActivityEnvironment().run(
        activities.run_node, NodeStepInput(run=_run(simulate=True), node_id="step")
    )
    complete = [e for e in published if isinstance(e, StepCompleteEvent)]
    assert [e.dry_run for e in complete] == [True]


async def test_a_live_listed_step_really_runs_in_a_test() -> None:
    activities, runs, store = _wired("test.send")
    await store.put_json(run_options_key("ws-1", "run-guard"), {"live": ["step"]})
    await ActivityEnvironment().run(
        activities.run_node, NodeStepInput(run=_run(simulate=True), node_id="step")
    )
    assert SendNode.calls == 1
    record = runs.records[-1]
    assert record.sent is not None and "dry_run" not in record.sent


async def test_a_step_that_cannot_dry_run_is_refused_before_it_executes() -> None:
    activities, runs, _ = _wired("test.charge")
    with pytest.raises(ApplicationError) as raised:
        await ActivityEnvironment().run(
            activities.run_node, NodeStepInput(run=_run(simulate=True), node_id="step")
        )
    assert ChargeNode.calls == 0
    assert raised.value.non_retryable
    assert "can't dry-run" in str(raised.value)
    assert "mock it in this test case or allow it to run" in str(raised.value)
    assert runs.records[-1].status == "failed"


async def test_a_published_run_is_never_guarded() -> None:
    activities, _, _ = _wired("test.charge")
    await ActivityEnvironment().run(
        activities.run_node, NodeStepInput(run=_run(simulate=False), node_id="step")
    )
    assert ChargeNode.calls == 1


def test_redaction_covers_credential_values_and_secret_keys() -> None:
    record = {
        "url": "https://x.example/bot1234567890:AAE/send",
        "query": {"api_key": "typed-in-key", "page": "2"},
        "headers": [["Authorization", "Basic abc"], ["Accept", "json"]],
        "body": {"password": "hunter2", "note": "token 1234567890:AAE inside"},
    }
    out = redact_sent(record, {"1234567890:AAE", "x"})
    assert out["url"] == f"https://x.example/bot{REDACTED}/send"
    assert out["query"] == {"api_key": REDACTED, "page": "2"}
    assert out["headers"] == [["Authorization", REDACTED], ["Accept", "json"]]
    assert out["body"] == {"password": REDACTED, "note": f"token {REDACTED} inside"}
