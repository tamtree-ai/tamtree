"""A pinned step records that it was pinned.

Run `01a0d34d` replayed eight pinned steps, and each was written as an ordinary
`succeeded` row with no cost — so the run read `free` next to steps that had
cost real money in the run the pins came from
(`changes/2026-09-25-metered-spend-contract`).
"""

from types import SimpleNamespace
from typing import Any, cast

from tamtree_engine import InMemoryObjectStore, RunInput, StepRecord
from tamtree_engine.activities.pipeline import PipelineActivities
from tamtree_kernel import FlowDefinition
from tamtree_plugin_sdk import Item


class _Runs:
    def __init__(self) -> None:
        self.records: list[StepRecord] = []

    async def record_step(self, record: StepRecord) -> None:
        self.records.append(record)


async def test_a_pinned_step_is_recorded_as_pinned_not_as_a_free_execution() -> None:
    definition = FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [{"id": "narrate", "type": "test.tts", "position": (0.0, 0.0)}],
            "connections": [],
            "nodes_in_order": ["narrate"],
            "pinned_data": {"narrate": [Item.model_validate({"json": {"audio": "x"}})]},
        }
    )
    runs = _Runs()
    activities = PipelineActivities(
        cast(Any, SimpleNamespace(object_store=InMemoryObjectStore(), runs=runs, events=None))
    )
    run = RunInput(run_id="run-1", flow_id="flow-1", flow_version=0, workspace_id="ws-1")

    await activities._precomplete_pinned(run, definition, definition.nodes[0])

    [record] = runs.records
    assert record.origin == "pinned"
    assert record.cost_source is None
    assert record.cost_usd is None


def test_an_executed_step_is_the_default_origin() -> None:
    record = StepRecord(
        run_id="r", workspace_id="w", node_id="n", node_type="t", step_index=0, status="running"
    )
    assert record.origin == "executed"
