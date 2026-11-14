"""Crew step mode S3: a lead's tool call parks as a `tool_calls` segment,
`CrewActivities.run_tool` runs each call as its own activity on `tq-tool`,
and the next segment resumes with every result keyed by interrupt id.

The harness is faked behind `SegmentRunner` and the tools behind the tool
runtime. What is exercised is the engine's half: parallel calls, each tool's
retry class (O14), a failure that is the lead's to handle (R2), a big result
travelling as a ref, and a finished tool not run again when the next segment
fails."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AsyncExitStack
from typing import Any

import pytest
from tamtree_engine import (
    TQ_DEFAULT,
    TQ_TOOL,
    CrewRunInput,
    CrewWorkflow,
    EngineSettings,
    InMemoryFlowProvider,
    InMemoryObjectStore,
    RunOutput,
    RuntimeContext,
)
from tamtree_engine.activities.crew import TOOL_RESULT_INLINE_BYTES
from tamtree_engine.temporal import create_worker
from tamtree_kernel import PluginRegistry
from tamtree_kernel.errors import TamtreeRunError
from tamtree_plugin_sdk import ToolLimits, ToolResult, ToolSpec
from tamtree_plugin_sdk.groups import GROUP_NODES
from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Replayer, UnsandboxedWorkflowRunner

from .test_crew_workflow import AgentRootNode, ScriptedRunner, SpyRunStore, crew_flow

Outcome = ToolResult | BaseException


class FakeTools:
    """A tool runtime that answers each tool id from its own queue of
    outcomes (a `ToolResult`, or an exception to raise), and records every
    attempt as (tool id, input, idempotency key)."""

    name = "fake"

    def __init__(self, outcomes: dict[str, list[Outcome]]) -> None:
        self.outcomes = {tool: list(queue) for tool, queue in outcomes.items()}
        self.calls: list[tuple[str, dict[str, Any], str | None]] = []

    async def execute(
        self,
        tool: ToolSpec,
        input: dict[str, Any],
        *,
        workspace_id: str,
        idempotency_key: str | None,
        limits: ToolLimits,
        binary_store: Any = None,
    ) -> ToolResult:
        self.calls.append((tool.id, input, idempotency_key))
        outcome = self.outcomes[tool.id].pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class FailsOnceRunner(ScriptedRunner):
    """Like `ScriptedRunner`, but its `fail_at`-th segment call raises a
    transient error once, as a worker dying mid-segment would."""

    def __init__(self, script: list[dict[str, Any]], *, fail_at: int) -> None:
        super().__init__(script)
        self.fail_at = fail_at
        self.failed = False

    async def run_segment(
        self,
        segment: dict[str, Any],
        *,
        heartbeat: Callable[..., None],
        reserve: Callable[[float], Awaitable[bool]] | None = None,
    ) -> dict[str, Any]:
        if len(self.calls) == self.fail_at and not self.failed:
            self.failed = True
            self.calls.append(segment)
            raise ConnectionError("worker went away")
        return await super().run_segment(segment, heartbeat=heartbeat)


def _ok(output: Any) -> ToolResult:
    return ToolResult(ok=True, output=output, error=None, duration_ms=3)


def _call(
    interrupt_id: str, tool_id: str, *, retry: str = "side_effect", q: str = "x"
) -> dict[str, Any]:
    return {
        "id": interrupt_id,
        "kind": "tool",
        "tool": {
            "call_id": f"call-{tool_id}",
            "spec": ToolSpec(id=tool_id, kind="native", retry=retry).model_dump(  # type: ignore[arg-type]
                mode="json"
            ),
            "input": {"q": q},
            "idempotency_key": f"run:1:call-{tool_id}",
            "limits": ToolLimits(timeout_s=5).model_dump(mode="json"),
        },
    }


def _parked(*calls: dict[str, Any]) -> dict[str, Any]:
    return {"kind": "tool_calls", "turns_used": 1, "tool_calls": list(calls)}


_FINAL = {"kind": "final_answer", "turns_used": 1, "answer": "done"}


@pytest.fixture(scope="module")
async def env() -> AsyncIterator[WorkflowEnvironment]:
    environment = await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    )
    try:
        yield environment
    finally:
        await environment.shutdown()


def _ctx(runner: ScriptedRunner, tools: FakeTools) -> RuntimeContext:
    registry = PluginRegistry()
    root = AgentRootNode()
    registry.register(GROUP_NODES, root.manifest.name, root, plugin="test-plugin")
    return RuntimeContext(
        registry=registry,
        settings=EngineSettings(),
        object_store=InMemoryObjectStore(),
        flows=InMemoryFlowProvider({("flow-crew", 1): crew_flow()}),
        runs=SpyRunStore(),
        crew=runner,
        tool_runtime=tools,
    )


async def _execute(client: Client, ctx: RuntimeContext, run_id: str) -> RunOutput:
    run = CrewRunInput(
        run_id=run_id,
        flow_id="flow-crew",
        flow_version=1,
        workspace_id="ws-1",
        conversation_id=f"conv-{run_id}",
    )
    async with AsyncExitStack() as stack:
        # The segment's queue and the tools' own: a `run_tool` with no poller
        # on `tq-tool` would never start.
        await stack.enter_async_context(create_worker(client, ctx, TQ_DEFAULT))
        await stack.enter_async_context(create_worker(client, ctx, TQ_TOOL))
        return await client.execute_workflow(
            CrewWorkflow.run, run, id=f"wf-{run_id}", task_queue=TQ_DEFAULT
        )


async def test_parallel_tools_run_as_activities_and_resume_together(
    env: WorkflowEnvironment,
) -> None:
    runner = ScriptedRunner([_parked(_call("int-a", "lookup"), _call("int-b", "search")), _FINAL])
    tools = FakeTools({"lookup": [_ok({"rows": 1})], "search": [_ok({"hits": 2})]})
    output = await _execute(env.client, _ctx(runner, tools), "run-tool-both")

    assert output.status == "succeeded"
    assert sorted(call[0] for call in tools.calls) == ["lookup", "search"]
    # The key minted by the harness at the call's own turn is the one sent.
    assert {call[2] for call in tools.calls} == {"run:1:call-lookup", "run:1:call-search"}
    resumed = runner.calls[1]["resume_value"]
    assert set(resumed) == {"int-a", "int-b"}
    assert resumed["int-a"]["output"] == {"rows": 1}
    assert resumed["int-b"]["output"] == {"hits": 2}


async def test_an_idempotent_tool_that_fails_once_is_retried_alone(
    env: WorkflowEnvironment,
) -> None:
    runner = ScriptedRunner(
        [_parked(_call("int-a", "lookup", retry="idempotent"), _call("int-b", "search")), _FINAL]
    )
    tools = FakeTools(
        {
            "lookup": [ConnectionError("reset by peer"), _ok({"rows": 1})],
            "search": [_ok({"hits": 2})],
        }
    )
    output = await _execute(env.client, _ctx(runner, tools), "run-tool-retry")

    assert output.status == "succeeded"
    assert [call[0] for call in tools.calls].count("lookup") == 2
    assert [call[0] for call in tools.calls].count("search") == 1  # its sibling ran once
    assert runner.calls[1]["resume_value"]["int-a"]["output"] == {"rows": 1}


async def test_a_side_effect_tool_is_attempted_once_and_its_failure_is_a_result(
    env: WorkflowEnvironment,
) -> None:
    runner = ScriptedRunner([_parked(_call("int-a", "send_email")), _FINAL])
    tools = FakeTools({"send_email": [ConnectionError("reset by peer")]})
    output = await _execute(env.client, _ctx(runner, tools), "run-tool-once")

    assert output.status == "succeeded"  # R2: the lead reads the failure
    assert [call[0] for call in tools.calls] == ["send_email"]
    answer = runner.calls[1]["resume_value"]["int-a"]
    assert answer["ok"] is False
    assert answer["error"].startswith("The tool send_email failed: ")
    assert answer["error"].endswith("No result came back.")
    # It raised rather than answered: an error result, as in process.
    assert answer["failed"] is True
    assert answer["code"] == "transient.network"
    assert answer["ref"].startswith("ERR-")


async def test_a_tool_s_config_fault_still_fails_the_turn(env: WorkflowEnvironment) -> None:
    """R2's rule: a `workflow`/`resource` fault fails the same way every time,
    so it is the person's to fix, not the lead's to work around."""
    runner = ScriptedRunner([_parked(_call("int-a", "lookup")), _FINAL])
    fault = TamtreeRunError.of("workflow.invalid_definition", "The tool is set up wrong.")
    tools = FakeTools({"lookup": [fault]})
    output = await _execute(env.client, _ctx(runner, tools), "run-tool-config")
    assert output.status == "failed"
    assert output.error is not None and "set up wrong" in output.error
    assert len(runner.calls) == 1  # never resumed


async def test_a_big_result_travels_as_a_ref(env: WorkflowEnvironment) -> None:
    runner = ScriptedRunner([_parked(_call("int-a", "lookup")), _FINAL])
    big = "x" * (TOOL_RESULT_INLINE_BYTES + 1)
    tools = FakeTools({"lookup": [_ok({"page": big})]})
    ctx = _ctx(runner, tools)
    await _execute(env.client, ctx, "run-tool-big")

    resumed = runner.calls[1]["resume_value"]
    assert resumed is not None
    answer = resumed["int-a"]
    assert set(answer) == {"ok", "output_ref"}
    assert ctx.object_store is not None
    stored = await ctx.object_store.get_json(answer["output_ref"])
    assert stored is not None
    assert stored["output"] == {"page": big}


async def test_two_big_results_with_the_same_call_id_are_stored_apart(
    env: WorkflowEnvironment,
) -> None:
    """Crew economy A1: some providers number call ids per reply, so two
    members working at once can both hold `call-lookup`. Each result is
    stored under its own call's idempotency key, and reads back as its own."""
    first, second = _call("int-a", "lookup"), _call("int-b", "lookup", q="y")
    first["tool"]["idempotency_key"] = "run:m:1:call-a:1:call-lookup"
    second["tool"]["idempotency_key"] = "run:m:1:call-b:1:call-lookup"
    runner = ScriptedRunner([_parked(first, second), _FINAL])
    pages = ["a" * (TOOL_RESULT_INLINE_BYTES + 1), "b" * (TOOL_RESULT_INLINE_BYTES + 1)]
    tools = FakeTools({"lookup": [_ok({"page": page}) for page in pages]})
    ctx = _ctx(runner, tools)
    await _execute(env.client, ctx, "run-tool-same-id")

    answers = runner.calls[1]["resume_value"]
    assert answers["int-a"]["output_ref"] != answers["int-b"]["output_ref"]
    assert ctx.object_store is not None
    read = set()
    for interrupt in ("int-a", "int-b"):
        stored = await ctx.object_store.get_json(answers[interrupt]["output_ref"])
        assert stored is not None
        read.add(stored["output"]["page"])
    assert read == set(pages)


async def test_a_finished_tool_is_not_run_again_when_the_next_segment_fails(
    env: WorkflowEnvironment,
) -> None:
    runner = FailsOnceRunner([_parked(_call("int-a", "lookup")), _FINAL], fail_at=1)
    tools = FakeTools({"lookup": [_ok({"rows": 1})]})
    output = await _execute(env.client, _ctx(runner, tools), "run-tool-kept")

    assert output.status == "succeeded"
    assert len(runner.calls) == 3  # the resume, its retry, and the answer
    assert [call[0] for call in tools.calls] == ["lookup"]
    # The retried segment resumes with the same, already-run result.
    assert runner.calls[2]["resume_value"] == runner.calls[1]["resume_value"]


# -- S4: the step-mode patch --------------------------------------------------


async def _history(client: Client, ctx: RuntimeContext, run_id: str) -> Any:
    run = CrewRunInput(
        run_id=run_id,
        flow_id="flow-crew",
        flow_version=1,
        workspace_id="ws-1",
        conversation_id=f"conv-{run_id}",
    )
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(create_worker(client, ctx, TQ_DEFAULT))
        await stack.enter_async_context(create_worker(client, ctx, TQ_TOOL))
        handle = await client.start_workflow(
            CrewWorkflow.run, run, id=f"wf-{run_id}", task_queue=TQ_DEFAULT
        )
        await handle.result()
        return await handle.fetch_history()


def _markers(history: Any) -> list[str]:
    """Every marker's name and details, as text: a patch marker is
    `core_patch` with the patch id among its details."""
    return [
        str(event.marker_recorded_event_attributes)
        for event in history.events
        if event.HasField("marker_recorded_event_attributes")
    ]


async def test_a_run_records_the_deprecated_patch_and_replays(env: WorkflowEnvironment) -> None:
    """O16: the `crew-step-mode` patch is deprecated, not dropped. A run still
    records its marker, so a history from before the removal (which carries
    it) and one from after replay on the same code."""
    runner = ScriptedRunner([_parked(_call("int-a", "lookup")), _FINAL])
    tools = FakeTools({"lookup": [_ok({"rows": 1})]})
    history = await _history(env.client, _ctx(runner, tools), "run-step-on")
    assert any("crew-step-mode" in marker for marker in _markers(history))

    replayer = Replayer(
        workflows=[CrewWorkflow],
        data_converter=pydantic_data_converter,
        workflow_runner=UnsandboxedWorkflowRunner(),
    )
    await replayer.replay_workflow(history)
