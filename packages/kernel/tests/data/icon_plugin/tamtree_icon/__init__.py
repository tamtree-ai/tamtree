"""A plugin that bundles a brand icon — fixture for the §17.2 icon path."""

from typing import Any, ClassVar

from tamtree_plugin_sdk.manifest import NodeManifest, PortSpec
from tamtree_plugin_sdk.nodes import ProgrammaticNode


def _manifest(name: str, icon: str | None) -> NodeManifest:
    return NodeManifest(
        name=name,
        display_name=name,
        description="fixture",
        category="Connectors",
        icon=icon,
        kind="action",
        inputs=[PortSpec()],
        outputs=[PortSpec()],
        params=[],
    )


class IconedNode(ProgrammaticNode):
    name: ClassVar[str] = "acme.iconed"
    manifest: ClassVar[NodeManifest] = _manifest("acme.iconed", "icons/mark.svg")

    async def execute(self, ctx: Any) -> dict[str, list[Any]]:
        return {"main": []}


class PlainNode(ProgrammaticNode):
    name: ClassVar[str] = "acme.plain"
    manifest: ClassVar[NodeManifest] = _manifest("acme.plain", None)

    async def execute(self, ctx: Any) -> dict[str, list[Any]]:
        return {"main": []}


class HostileNode(ProgrammaticNode):
    name: ClassVar[str] = "acme.hostile"
    manifest: ClassVar[NodeManifest] = _manifest("acme.hostile", "icons/hostile.svg")

    async def execute(self, ctx: Any) -> dict[str, list[Any]]:
        return {"main": []}


class MissingIconNode(ProgrammaticNode):
    name: ClassVar[str] = "acme.missing"
    manifest: ClassVar[NodeManifest] = _manifest("acme.missing", "icons/nope.svg")

    async def execute(self, ctx: Any) -> dict[str, list[Any]]:
        return {"main": []}


class EscapingNode(ProgrammaticNode):
    name: ClassVar[str] = "acme.escaping"
    manifest: ClassVar[NodeManifest] = _manifest("acme.escaping", "../../../etc/passwd.svg")

    async def execute(self, ctx: Any) -> dict[str, list[Any]]:
        return {"main": []}


NODES = [IconedNode, PlainNode]
