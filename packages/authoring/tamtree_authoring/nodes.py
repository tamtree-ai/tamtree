"""B2 — typed node factories generated from the installed `NodeManifest`s.

`nodes.<type>(param=..., ...)` returns a `NodeSpec` for that node, validating
param names against the manifest at author time (an undeclared param raises
`TypeError` before you ever compile). The namespace is built from the local
plugin registry at first use — nothing is codegen'd or committed, so it always
reflects exactly the nodes installed in the developer's environment.

Access a node by the last segment of its type (`nodes.slack_post_message`,
`nodes.set`; Python keywords get a trailing underscore, so `tamtree.if` is
`nodes.if_`), or unambiguously by full type via `nodes["tamtree.if"]`.
"""

from __future__ import annotations

import keyword
from typing import TYPE_CHECKING, Any, cast

from tamtree_kernel import PluginRegistry

from tamtree_authoring.builders import NodeSpec, node

if TYPE_CHECKING:
    from tamtree_plugin_sdk import NodeManifest

__all__ = ["NodeFactory", "NodeNamespace", "nodes"]


def _short(node_type: str) -> str:
    name = node_type.rsplit(".", 1)[-1]
    return f"{name}_" if keyword.iskeyword(name) else name


class NodeFactory:
    """A callable that builds a `NodeSpec` for one node type, rejecting params
    the manifest does not declare."""

    def __init__(self, node_type: str, manifest: NodeManifest) -> None:
        self.type = node_type
        self.manifest = manifest
        self._params = {param.name for param in manifest.params}

    def __call__(
        self,
        *,
        name: str | None = None,
        credentials: dict[str, str] | None = None,
        settings: dict[str, Any] | None = None,
        **params: Any,
    ) -> NodeSpec:
        unknown = sorted(set(params) - self._params)
        if unknown:
            declared = ", ".join(sorted(self._params)) or "(none)"
            raise TypeError(f"{self.type} has no param {unknown!r}; declared params: {declared}")
        return node(self.type, name=name, credentials=credentials, settings=settings, **params)


class NodeNamespace:
    """Typed factories for every node in a registry, by short name or full type."""

    def __init__(self, registry: PluginRegistry | None = None) -> None:
        if registry is None:
            registry = PluginRegistry()
            registry.discover()
        self._by_type: dict[str, NodeFactory] = {}
        self._by_short: dict[str, list[str]] = {}
        for node_type, impl in registry.nodes().items():
            self._by_type[node_type] = NodeFactory(node_type, impl.manifest)
            self._by_short.setdefault(_short(node_type), []).append(node_type)

    def __getitem__(self, node_type: str) -> NodeFactory:
        try:
            return self._by_type[node_type]
        except KeyError:
            raise KeyError(f"no node of type {node_type!r} is installed") from None

    def __getattr__(self, name: str) -> NodeFactory:
        if name.startswith("_"):
            raise AttributeError(name)
        matches = self._by_short.get(name, [])
        if not matches:
            raise AttributeError(f"no installed node has the short name {name!r}")
        if len(matches) > 1:
            raise AttributeError(
                f"{name!r} is ambiguous across {matches}; use nodes[<full.type>] instead"
            )
        return self._by_type[matches[0]]

    def __dir__(self) -> list[str]:
        return sorted(self._by_short)


class _LazyNodeNamespace:
    """The default `nodes` — built from the local registry on first use, so
    `import tamtree_authoring` stays cheap and registry-independent."""

    def __init__(self) -> None:
        self._impl: NodeNamespace | None = None

    def _resolve(self) -> NodeNamespace:
        if self._impl is None:
            self._impl = NodeNamespace()
        return self._impl

    def __getattr__(self, name: str) -> NodeFactory:
        if name.startswith("_"):
            raise AttributeError(name)
        return cast("NodeFactory", getattr(self._resolve(), name))

    def __getitem__(self, node_type: str) -> NodeFactory:
        return self._resolve()[node_type]

    def __dir__(self) -> list[str]:
        return dir(self._resolve())


nodes = _LazyNodeNamespace()
