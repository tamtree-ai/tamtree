"""P5.1 programmatic node base and abstract manifest marker."""

from typing import ClassVar

from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest, PortSpec, ProgrammaticNode


class _ConcreteConnector(ProgrammaticNode):
    manifest: ClassVar[NodeManifest] = NodeManifest(
        name="tamtree-kernel-tests.concrete_connector",
        display_name="Concrete connector",
        description="Registered connector",
        category="connectors",
        kind="action",
        inputs=[PortSpec(name="main")],
        outputs=[PortSpec(name="main")],
        params=[],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": ctx.input_items()}


def test_programmatic_node_execute_roundtrip() -> None:
    import asyncio

    from tamtree_plugin_sdk.testing import FakeExecutionContext

    async def _run() -> None:
        outputs = await _ConcreteConnector().execute(
            FakeExecutionContext(inputs={"main": [Item.model_validate({"json": {"ok": True}})]})
        )
        assert outputs["main"][0].json_["ok"] is True

    asyncio.run(_run())


def test_abstract_manifest_flag() -> None:
    manifest = NodeManifest(
        name="tamtree-kernel-tests.base",
        display_name="Base",
        description="Not in palette",
        category="connectors",
        kind="action",
        abstract=True,
        inputs=[PortSpec(name="main")],
        outputs=[PortSpec(name="main")],
        params=[],
    )
    assert manifest.abstract is True
