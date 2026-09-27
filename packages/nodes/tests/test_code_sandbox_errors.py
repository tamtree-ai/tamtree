"""What the Code node *reports* when a SEC-D1 control fires.

The controls themselves — and their mechanism tests — live in
`tamtree_exec.sandbox` and `packages/exec/tests/test_sandbox.py` since the
external-runtime move (D16): the isolation logic is SDK surface, so the App
Runtime agent in `tamtree-runtime` installs the wheel instead of forking it.
What stayed here is the half that is genuinely about the node — that a refused
payload reaches the author as plain language rather than as a raw
`PayloadTooLarge`, and that items still round-trip through the hardened
sandbox.
"""

import pytest
from tamtree_nodes import CodeNode
from tamtree_nodes.testing import NodeTestContext
from tamtree_plugin_sdk import Item


def _ctx(code: str, **params: object) -> NodeTestContext:
    return NodeTestContext(
        inputs={"main": []}, params={"language": "python", "code": code, **params}
    )


async def test_code_node_reports_oversized_output_in_plain_language() -> None:
    code = "items = [{'json': {'blob': 'x' * 1024 * 1024}} for _ in range(12)]"
    with pytest.raises(RuntimeError, match="more than 10 MB of output"):
        await CodeNode().execute(_ctx(code))


async def test_network_is_still_denied_where_namespaces_are_unavailable() -> None:
    # macOS dev has no netns; the audit hook must still fail the connection
    # closed, which is exactly the defense-in-depth SEC-D1 asks for.
    code = "import socket\nsocket.create_connection(('127.0.0.1', 9), timeout=1)"
    with pytest.raises(RuntimeError, match="network access is disabled"):
        await CodeNode().execute(_ctx(code))


async def test_items_still_round_trip_under_the_hardened_sandbox() -> None:
    ctx = NodeTestContext(
        inputs={"main": [Item.model_validate({"json": {"n": 3}})]},
        params={
            "language": "python",
            "code": "items = [{'json': {'n': item['json']['n'] + 1}} for item in items]",
        },
    )
    outputs = await CodeNode().execute(ctx)
    assert [item.json_ for item in outputs["main"]] == [{"n": 4}]
