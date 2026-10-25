"""sheet-records: a failed or cancelled run gives back the records it took.

`release_record_claims` against the real activities, a real Take next record
node and an in-memory source — the claim is made by `run_node` exactly as a
run makes it, so the release is tested against a genuine claim, not a staged one.
"""

from collections.abc import Mapping
from typing import Any

from tamtree_engine import (
    EngineSettings,
    FinalizeRunInput,
    InMemoryObjectStore,
    NodeStepInput,
    PipelineActivities,
    RunInput,
    RuntimeContext,
)
from tamtree_kernel import FlowDefinition, PluginRegistry
from tamtree_nodes.records import TakeNextRecordNode
from tamtree_plugin_sdk import ExecutionContext, Record, RecordQuery, RecordSourceError
from tamtree_plugin_sdk.groups import GROUP_NODES, GROUP_RECORD_SOURCES
from tamtree_plugin_sdk.testing import InMemoryRecordSource
from temporalio.testing import ActivityEnvironment

from .test_lifecycle import FakeEventPublisher, FakeRunStore

RUN = RunInput(run_id="run-1", flow_id="flow-1", flow_version=1, workspace_id="ws-1")


class StaticFlowProvider:
    def __init__(self, definition: FlowDefinition) -> None:
        self._definition = definition

    async def load(self, workspace_id: str, flow_id: str, flow_version: int) -> FlowDefinition:
        return self._definition

    async def resolve_published(self, workspace_id: str, flow_id: str) -> Any | None:
        return None


def _flow(**params: Any) -> FlowDefinition:
    claim = {
        "source": "memory",
        "location": {"table": "videos"},
        "filters": [{"column": "Status", "value": "TODO"}],
        "claim_column": "Status",
        **params,
    }
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [
                {
                    "id": "take",
                    "type": "tamtree.records_claim",
                    "position": (0.0, 0.0),
                    "params": claim,
                }
            ],
            "connections": [],
            "nodes_in_order": ["take"],
        }
    )


def _videos() -> InMemoryRecordSource:
    return InMemoryRecordSource(
        {"videos": [{"Title": "Coffee", "Status": "TODO"}, {"Title": "Tea", "Status": "DONE"}]}
    )


def _activities(source: InMemoryRecordSource, definition: FlowDefinition) -> PipelineActivities:
    registry = PluginRegistry()
    node = TakeNextRecordNode()
    registry.register(GROUP_NODES, node.manifest.name, node, plugin="test-plugin")
    registry.register(GROUP_RECORD_SOURCES, source.name, source, plugin="test-plugin")
    return PipelineActivities(
        RuntimeContext(
            registry=registry,
            settings=EngineSettings(),
            object_store=InMemoryObjectStore(),
            flows=StaticFlowProvider(definition),
            runs=FakeRunStore(),
            events=FakeEventPublisher(),
        )
    )


async def _claimed(source: InMemoryRecordSource, definition: FlowDefinition) -> PipelineActivities:
    activities = _activities(source, definition)
    env = ActivityEnvironment()
    await env.run(activities.load_execution_plan, RUN)
    await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="take"))
    assert source.rows("videos")[0]["Status"] == "In progress"
    assert source.markers("videos")[0].claimed_by == "run-1"
    return activities


async def test_a_failed_run_puts_the_record_back() -> None:
    source = _videos()
    activities = await _claimed(source, _flow())
    released = await ActivityEnvironment().run(
        activities.release_record_claims, FinalizeRunInput(run=RUN, status="failed")
    )
    assert released == 1
    assert source.rows("videos")[0] == {"Title": "Coffee", "Status": "TODO"}
    assert source.markers("videos")[0].claimed_by is None


async def test_a_cancelled_run_can_mark_the_record_failed_and_say_why() -> None:
    source = _videos()
    definition = _flow(if_run_fails="mark", error_column="Notes")
    activities = await _claimed(source, definition)
    await ActivityEnvironment().run(
        activities.release_record_claims, FinalizeRunInput(run=RUN, status="cancelled")
    )
    assert source.rows("videos")[0] == {
        "Title": "Coffee",
        "Status": "Failed",
        "Notes": "The run was cancelled.",
    }


async def test_keep_leaves_the_claim_for_its_lease() -> None:
    source = _videos()
    activities = await _claimed(source, _flow(if_run_fails="keep"))
    released = await ActivityEnvironment().run(
        activities.release_record_claims, FinalizeRunInput(run=RUN, status="failed")
    )
    assert released == 0
    assert source.markers("videos")[0].claimed_by == "run-1"


class _DownSource(InMemoryRecordSource):
    async def find(
        self,
        ctx: ExecutionContext,
        location: Mapping[str, Any],
        query: RecordQuery,
        *,
        key_column: str | None = None,
    ) -> list[Record]:
        if query.claimed_by is not None and not query.filters:
            raise RecordSourceError("the sheet is unreachable")
        return await super().find(ctx, location, query, key_column=key_column)


async def test_a_source_that_is_down_never_blocks_the_release() -> None:
    """Best effort: the run still reaches its terminal row; the lease covers it."""
    source = _DownSource(
        {"videos": [{"Title": "Coffee", "Status": "TODO"}]},
    )
    activities = _activities(source, _flow())
    released = await ActivityEnvironment().run(
        activities.release_record_claims, FinalizeRunInput(run=RUN, status="failed")
    )
    assert released == 0
