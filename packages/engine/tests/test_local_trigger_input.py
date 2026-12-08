"""`run_flow_locally` can hand the flow a trigger payload.

The Manual Trigger has always passed through whatever was staged as its input
("an eval case's staged input, a CLI/editor run's payload" — its own docstring),
but nothing on the `tamtree run` path ever staged one. So a flow whose trigger
expects data was editor-only: not scriptable from a shell, a CI job or a cron
wrapper, which is most of the reason to have a CLI runner at all.

The failure this closes is quiet, not loud. Without a payload the trigger emits
one empty item and `{{ $json['topic'] }}` resolves to nothing, so the run
*succeeds* having done the wrong work — which is why the value is asserted here,
not merely the status.
"""

from collections.abc import AsyncIterator

import pytest
from tamtree_engine.local import run_flow_locally
from tamtree_kernel import FlowDefinition, PluginRegistry
from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment

ECHO = FlowDefinition.model_validate(
    {
        "flow_type": "pipeline",
        "nodes": [
            {"id": "start", "type": "tamtree.manual_trigger", "position": (0.0, 0.0)},
            {
                "id": "echo",
                "type": "tamtree.set",
                "position": (1.0, 0.0),
                "params": {"fields": {"seen": "{{ $json['topic'] }}"}},
            },
        ],
        "connections": [{"from_node": "start", "to_node": "echo"}],
        "nodes_in_order": ["start", "echo"],
    }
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


@pytest.fixture(scope="module")
def registry() -> PluginRegistry:
    reg = PluginRegistry()
    reg.discover()  # the real Manual Trigger and Set Fields nodes
    return reg


async def test_the_trigger_payload_reaches_the_flow(
    client: Client, registry: PluginRegistry
) -> None:
    result = await run_flow_locally(
        client, ECHO, registry=registry, trigger_input={"topic": "sea otters"}
    )

    assert result.output.status == "succeeded"
    assert [item["json"]["seen"] for item in result.node_outputs["echo"]["main"]] == ["sea otters"]
    # The trigger passed the payload through rather than inventing an item.
    assert result.node_outputs["start"]["main"] == [
        {"json": {"topic": "sea otters"}, "binary": None}
    ]


async def test_no_payload_still_runs_on_one_empty_item(
    client: Client, registry: PluginRegistry
) -> None:
    """The behaviour every existing caller depends on, unchanged."""
    result = await run_flow_locally(client, ECHO, registry=registry)

    assert result.output.status == "succeeded"
    assert result.node_outputs["start"]["main"] == [{"json": {}, "binary": None}]
    # And this is the quiet wrong answer the flag exists to prevent: the run
    # succeeded, and the field the flow is about is null.
    assert [item["json"]["seen"] for item in result.node_outputs["echo"]["main"]] == [None]
