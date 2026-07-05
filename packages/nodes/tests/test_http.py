"""P1.7: HTTP Request node — once per input item, per-item resolution,
JSON/text response handling, only via ctx.http() (§17.3)."""

import json

import httpx
import pytest
from tamtree_nodes import HttpRequestNode
from tamtree_nodes.testing import NodeTestContext
from tamtree_sdk import Item


def _transport(responses: list[httpx.Response]) -> tuple[httpx.MockTransport, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return responses[len(seen) - 1]

    return httpx.MockTransport(handler), seen


async def test_requests_once_per_input_item_with_per_item_url() -> None:
    transport, seen = _transport(
        [
            httpx.Response(200, json={"id": 1}),
            httpx.Response(404, text="missing"),
        ]
    )
    ctx = NodeTestContext(
        transport=transport,
        inputs={"main": [Item.model_validate({"json": {"id": n}}) for n in (1, 2)]},
        params={
            "method": "GET",
            "url": lambda item: f"https://api.test/things/{item.json_['id']}" if item else "",
        },
    )
    outputs = await HttpRequestNode().execute(ctx)
    assert [str(request.url) for request in seen] == [
        "https://api.test/things/1",
        "https://api.test/things/2",
    ]
    bodies = [item.json_ for item in outputs["main"]]
    assert bodies[0]["status"] == 200
    assert bodies[0]["body"] == {"id": 1}  # json content-type -> parsed
    assert bodies[1]["status"] == 404
    assert bodies[1]["body"] == "missing"  # text content-type -> raw text


async def test_sends_method_headers_query_and_json_body() -> None:
    transport, seen = _transport([httpx.Response(201, json={"ok": True})])
    ctx = NodeTestContext(
        transport=transport,
        params={
            "method": "POST",
            "url": "https://api.test/create",
            "headers": {"x-api-key": "k1"},
            "query": {"dry_run": "1"},
            "body": {"name": "Ada"},
        },
    )
    outputs = await HttpRequestNode().execute(ctx)  # zero inputs -> runs once
    (request,) = seen
    assert request.method == "POST"
    assert request.url.params["dry_run"] == "1"
    assert request.headers["x-api-key"] == "k1"
    assert json.loads(request.content) == {"name": "Ada"}
    assert [item.json_["status"] for item in outputs["main"]] == [201]


async def test_rejects_bad_url_and_method() -> None:
    transport, _ = _transport([])
    with pytest.raises(ValueError, match="url"):
        await HttpRequestNode().execute(NodeTestContext(transport=transport, params={"url": None}))
    with pytest.raises(ValueError, match="unsupported HTTP method"):
        await HttpRequestNode().execute(
            NodeTestContext(
                transport=transport, params={"url": "https://api.test", "method": "TRACE"}
            )
        )
