"""Programmatic connector base (WS2, P5.1).

The launch connectors subclass ``ProgrammaticNode`` and implement ``execute``.
Declarative ``HttpOperationSpec`` execution is no longer deferred: the spec and
its runtime ship (§17.3, ``tamtree_nodes.declarative``) and serve the declarative
tier. What remains is wiring declarative *nodes* into the palette, so a node still
arrives here.
"""

from typing import ClassVar

from tamtree_sdk.context import ExecutionContext
from tamtree_sdk.items import Item
from tamtree_sdk.manifest import NodeManifest

__all__ = ["ProgrammaticNode"]


class ProgrammaticNode:
    """Base class for programmatic connector nodes (§17.3).

    Subclasses set ``manifest`` and implement ``execute``. Abstract manifests
    (``manifest.abstract is True``) are not registered in the palette.
    """

    manifest: ClassVar[NodeManifest]

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        raise NotImplementedError(f"{type(self).__name__}.execute")
