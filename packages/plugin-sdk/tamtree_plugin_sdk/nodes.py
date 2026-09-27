"""Programmatic connector base (WS2, P5.1).

The launch connectors subclass ``ProgrammaticNode`` and implement ``execute``.
This is the **code** tier of the node family. Since H6 a node may equally arrive
as a ``Node`` resource — a workspace's YAML row, interpreted by the generic
§17.3 runtime (``tamtree_kernel.declarative_node_spec``) — and the two are
indistinguishable downstream of the palette: both materialize a ``NodeManifest``
and both execute as an ordinary step. Subclass this when the operation is not a
REST call, or needs a library, or transforms data on the way through.
"""

from typing import ClassVar

from tamtree_plugin_sdk.context import ExecutionContext
from tamtree_plugin_sdk.items import Item
from tamtree_plugin_sdk.manifest import NodeManifest

__all__ = ["ProgrammaticNode"]


class ProgrammaticNode:
    """Base class for programmatic connector nodes (§17.3).

    Subclasses set ``manifest`` and implement ``execute``. Abstract manifests
    (``manifest.abstract is True``) are not registered in the palette.
    """

    manifest: ClassVar[NodeManifest]

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        raise NotImplementedError(f"{type(self).__name__}.execute")
