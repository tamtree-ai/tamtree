"""P1.7: HTTP Request node — once per input item, per-item resolution,
JSON/text response handling, only via ctx.http() (§17.3)."""

import httpx
import pytest
from tamtree_nodes import HttpRequestNode
from tamtree_sdk import Item
from tamtree_sdk.testing import NodeTestKit


async def test_requests_once_per_input_item_with_per_item_url() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .inputs("main", [Item.model_validate({"json": {"id": n}}) for n in (1, 2)])
        .params(
            method="GET",
            url=lambda item: f"https://api.test/things/{item.json_['id']}" if item else "",
        )
        .responses(
            [
                httpx.Response(200, json={"id": 1}),
                httpx.Response(404, text="missing"),
            ]
        )
    )
    outputs = await kit.run()
    assert [str(request.url) for request in kit.requests] == [
        "https://api.test/things/1",
        "https://api.test/things/2",
    ]
    bodies = [item.json_ for item in outputs["main"]]
    assert bodies[0]["status"] == 200
    assert bodies[0]["body"] == {"id": 1}
    assert bodies[1]["status"] == 404
    assert bodies[1]["body"] == "missing"


async def test_sends_method_headers_query_and_json_body() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(
            method="POST",
            url="https://api.test/create",
            headers={"x-api-key": "k1"},
            query={"dry_run": "1"},
            body={"name": "Ada"},
        )
        .responses([httpx.Response(201, json={"ok": True})])
    )
    outputs = await kit.run()
    kit.assert_request(0, method="POST", url="https://api.test/create", json_body={"name": "Ada"})
    assert kit.requests[0].url.params["dry_run"] == "1"
    assert kit.requests[0].headers["x-api-key"] == "k1"
    assert [item.json_["status"] for item in outputs["main"]] == [201]


async def test_rejects_bad_url_and_method() -> None:
    kit = NodeTestKit(HttpRequestNode()).responses([])
    with pytest.raises(ValueError, match="url"):
        await kit.params(url=None).run()
    with pytest.raises(ValueError, match="unsupported HTTP method"):
        await kit.params(url="https://api.test", method="TRACE").run()
