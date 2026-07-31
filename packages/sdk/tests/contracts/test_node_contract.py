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


async def test_fake_context_resolves_agents_and_skill_versions() -> None:
    """§17.3: the Agent step's two reads. `resolve_agent` yields None for an
    agent that is gone or unpublished; `skill_versions` yields the stored rows
    for the ids it knows, in the store's order — matching ids to rows and
    reading `scan_status` belong to the caller (SKILL.md is the AI layer's
    format, not this seam's)."""
    ctx = FakeExecutionContext(
        agents={"a1": {"instructions": "Summarize.", "skills": ["s2", "s1"], "tools": []}},
        skills={
            "s1": {"id": "s1", "name": "one", "content_md": "# one", "scan_status": "clean"},
            "s2": {"id": "s2", "name": "two", "content_md": "# two", "scan_status": "quarantined"},
        },
    )
    agent = await ctx.resolve_agent("a1")
    assert agent is not None and agent["instructions"] == "Summarize."
    assert await ctx.resolve_agent("gone") is None

    versions = await ctx.skill_versions(agent["skills"])
    assert [version["id"] for version in versions] == ["s1", "s2"]  # store order, not attach order
    assert [version["scan_status"] for version in versions] == ["clean", "quarantined"]
    assert await ctx.skill_versions(["unknown"]) == []
