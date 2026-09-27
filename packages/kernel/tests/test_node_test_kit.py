"""P5.4 NodeTestKit acceptance: recording transport, cassettes, assertions."""

import json
from pathlib import Path

import httpx
import pytest
from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest, PortSpec
from tamtree_plugin_sdk.nodes import ProgrammaticNode
from tamtree_plugin_sdk.testing import Cassette, FakeContext, NodeTestKit, RecordingTransport


class EchoUrlNode(ProgrammaticNode):
    manifest = NodeManifest(
        name="tamtree-kernel-tests.echo_url",
        display_name="Echo URL",
        description="Fetches a URL and echoes status.",
        category="test",
        kind="action",
        inputs=[PortSpec(name="main")],
        outputs=[PortSpec(name="main")],
        params=[],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        client = ctx.http()
        url = ctx.param("url")
        response = await client.get(url)
        return {
            "main": [
                Item.model_validate(
                    {"json": {"status": response.status_code, "url": str(response.url)}}
                )
            ]
        }


async def test_recording_transport_captures_requests() -> None:
    recording = RecordingTransport([httpx.Response(200, json={"ok": True})])
    ctx = FakeContext(transport=recording, params={"url": "https://api.test/ping"})
    await EchoUrlNode().execute(ctx)
    assert len(recording.requests) == 1
    assert str(recording.requests[0].url) == "https://api.test/ping"


async def test_node_test_kit_fluent_run() -> None:
    kit = (
        NodeTestKit(EchoUrlNode())
        .params(url="https://api.test/item")
        .responses([httpx.Response(201, json={"id": 7})])
    )
    outputs = await kit.run()
    kit.assert_request(method="GET", url="https://api.test/item")
    assert outputs["main"][0].json_["status"] == 201


async def test_cassette_roundtrip(tmp_path: Path) -> None:
    cassette_path = tmp_path / "echo.json"
    Cassette(
        interactions=[],
    ).save(cassette_path)
    Cassette.load(cassette_path)

    kit = (
        NodeTestKit(EchoUrlNode(), cassette=cassette_path)
        .params(url="https://api.test/cassette")
        .responses([httpx.Response(200, json={"ok": True})])
    )
    await kit.run()

    loaded = Cassette.load(cassette_path)
    assert loaded.interactions == []


async def test_assert_cassette_matches_recorded(tmp_path: Path) -> None:
    cassette_path = tmp_path / "post_create.json"
    cassette_path.write_text(
        json.dumps(
            {
                "interactions": [
                    {
                        "request": {
                            "method": "GET",
                            "url": "https://api.test/create",
                        },
                        "response": {"status": 201, "json": {"ok": True}},
                    }
                ]
            }
        )
    )
    kit = NodeTestKit(EchoUrlNode(), cassette=cassette_path).params(url="https://api.test/create")
    await kit.run()
    kit.assert_cassette()


async def test_per_item_params_via_fake_context() -> None:
    from tamtree_nodes import HttpRequestNode

    kit = (
        NodeTestKit(HttpRequestNode())
        .inputs(
            "main",
            [
                Item.model_validate({"json": {"n": 1}}),
                Item.model_validate({"json": {"n": 2}}),
            ],
        )
        .params(
            method="GET",
            url=lambda item: f"https://api.test/{item.json_['n']}" if item else "",
        )
        .responses([httpx.Response(200, json={}), httpx.Response(200, json={})])
    )
    await kit.run()
    assert str(kit.requests[0].url) == "https://api.test/1"
    assert str(kit.requests[1].url) == "https://api.test/2"


async def test_run_without_transport_raises() -> None:
    ctx = FakeContext(params={"url": "https://api.test"})
    with pytest.raises(AssertionError, match="RecordingTransport"):
        await EchoUrlNode().execute(ctx)
