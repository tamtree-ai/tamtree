"""A minimal pass-through node through the §17.2/§17.3 Node contract base."""

from typing import ClassVar

from tamtree_sdk import ExecutionContext, Item, Node, NodeManifest, PortSpec
from tamtree_sdk.testing import FakeExecutionContext, NodeContract


class EchoNode:
    manifest: ClassVar[NodeManifest] = NodeManifest(
        name="tamtree-sdk-tests.echo",
        display_name="Echo",
        description="Passes input items through unchanged",
        category="utility",
        kind="action",
        inputs=[PortSpec(name="main")],
        outputs=[PortSpec(name="main")],
        params=[],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": ctx.input_items()}


class TestEchoNodeContract(NodeContract):
    def make_node(self) -> EchoNode:
        return EchoNode()


async def test_fake_context_satisfies_execution_context_protocol() -> None:
    ctx = FakeExecutionContext()
    assert isinstance(ctx, ExecutionContext)
    ref = await ctx.put_binary(b"abc", "text/plain", file_name="a.txt")
    assert await ctx.get_binary(ref) == b"abc"
    assert ref.storage_key == "ws/ws_test/binary/bin_0"


def test_echo_node_satisfies_node_protocol() -> None:
    assert isinstance(EchoNode(), Node)
