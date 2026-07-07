"""Programmatic connector base (WS2, P5.1).

Declarative ``HttpOperationSpec`` execution is deferred to v1.1 (OC3, §14.1);
v1.0 launch connectors subclass ``ProgrammaticNode`` and implement ``execute``.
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
