"""Typed builders for the DP-B authoring SDK.

`Pipeline` / `Crew` collect `node(...)` steps and `>>` connections in the
developer's own code, then `.compile()` (see `compiler.py`) emits a canonical
§17.10 `FlowDefinition` — the same artifact the editor saves, validated by the
same single validation function. Nothing here is a runtime: the builders only
describe a graph; the engine still executes the compiled definition.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from tamtree_kernel import FlowDefinition, PluginRegistry


class AuthoringError(Exception):
    """A builder was used in a way that cannot produce a valid flow."""


@dataclass
class NodeSpec:
    """One authored node, before id assignment / compilation."""

    type: str
    name: str | None = None
    params: dict[str, Any] = field(default_factory=dict)
    credentials: dict[str, str] = field(default_factory=dict)
    settings: dict[str, Any] = field(default_factory=dict)


@dataclass
class _Edge:
    from_node: NodeSpec
    from_port: str
    to_node: NodeSpec
    to_port: str


def node(
    type: str,
    *,
    name: str | None = None,
    credentials: dict[str, str] | None = None,
    settings: dict[str, Any] | None = None,
    **params: Any,
) -> NodeSpec:
    """Author a node by manifest type name and keyword params.

    `name` seeds the compiled node id (slugified, collision-suffixed); omitted,
    the id derives from the type's last segment. B2's `nodes.<type>(...)`
    factories are thin typed wrappers over this.
    """
    return NodeSpec(
        type=type,
        name=name,
        params=dict(params),
        credentials=dict(credentials or {}),
        settings=dict(settings or {}),
    )


class PortRef:
    """A specific output port of a node, so `a.port("true") >> b` connects the
    `true` branch. `a >> b` uses the default `main` port."""

    def __init__(self, flow: _FlowBuilder, node: NodeSpec, port: str) -> None:
        self._flow = flow
        self._node = node
        self._port = port

    def __rshift__(self, target: NodeSpec | NodeRef | PortRef) -> NodeRef:
        return self._flow._connect(self._node, self._port, target)


class NodeRef:
    """Handle returned by `flow.add(...)`; supports `ref >> other` and
    `ref.port("true")`. Wraps the underlying `NodeSpec`."""

    def __init__(self, flow: _FlowBuilder, spec: NodeSpec) -> None:
        self._flow = flow
        self.spec = spec

    def port(self, name: str) -> PortRef:
        return PortRef(self._flow, self.spec, name)

    def __rshift__(self, target: NodeSpec | NodeRef | PortRef) -> NodeRef:
        return self._flow._connect(self.spec, "main", target)


def _as_spec(target: NodeSpec | NodeRef | PortRef) -> tuple[NodeSpec, str]:
    if isinstance(target, PortRef):
        return target._node, target._port
    if isinstance(target, NodeRef):
        return target.spec, "main"
    return target, "main"


class _FlowBuilder:
    """Shared collection + connection logic for `Pipeline` and `Crew`."""

    flow_type: str

    def __init__(self, name: str) -> None:
        self.name = name
        self._nodes: list[NodeSpec] = []
        self._edges: list[_Edge] = []

    def add(self, spec: NodeSpec) -> NodeRef:
        """Register a node (in declaration order — the stable tie-break for ids
        and topological ordering) and return a handle for wiring."""
        self._nodes.append(spec)
        return NodeRef(self, spec)

    def _connect(
        self, from_node: NodeSpec, from_port: str, target: NodeSpec | NodeRef | PortRef
    ) -> NodeRef:
        to_node, to_port = _as_spec(target)
        for endpoint in (from_node, to_node):
            if endpoint not in self._nodes:
                raise AuthoringError(
                    f"node {endpoint.type!r} is connected but was never added to the flow — "
                    "call flow.add(...) on every node before wiring it"
                )
        self._edges.append(_Edge(from_node, from_port, to_node, to_port))
        return NodeRef(self, to_node)

    def compile(self, *, registry: PluginRegistry | None = None) -> FlowDefinition:
        """Compile this builder to a validated §17.10 `FlowDefinition`."""
        from tamtree_authoring.compiler import compile_flow

        return compile_flow(self, registry=registry)


class Pipeline(_FlowBuilder):
    """A pipeline flow: trigger/action steps wired over data edges."""

    flow_type = "pipeline"


class Crew(_FlowBuilder):
    """A crew flow: a single lead `Agent` (plus cluster attachments). A crew has
    no triggers — it starts from a conversation (§17.10 WS5)."""

    flow_type = "crew"

    def agent(self, agent_id: str, *, name: str | None = None, **params: Any) -> NodeRef:
        """Add the crew's lead agent (a `tamtree.agent` node referencing a
        standalone Agent by id)."""
        return self.add(Agent(agent_id, name=name, **params))


def Member(name: str, agent_id: str, *, description: str = "", **overrides: Any) -> dict[str, Any]:
    """One crew member: a named seat based on a workspace agent. `overrides`
    are what this crew changes about the agent (`instructions`, `tool_ids`,
    …), read by the harness's member rules."""
    if not agent_id:
        raise AuthoringError(f"crew member {name!r} needs an agent_id")
    return {"name": name, "description": description, "agent_id": agent_id, **overrides}


def _check_members(members: object) -> None:
    """Every agent in a crew is a workspace agent (lead agent authoring): a
    member entry written as a plain dict still has to name one."""
    if members is None:
        return
    if not isinstance(members, list):
        raise AuthoringError("members must be a list of Member(...) entries")
    for entry in members:
        if not isinstance(entry, dict) or not entry.get("agent_id"):
            label = entry.get("name") if isinstance(entry, dict) else entry
            raise AuthoringError(
                f"crew member {label!r} needs an agent_id — use Member(name, agent_id)"
            )


def Agent(agent_id: str, *, name: str | None = None, **params: Any) -> NodeSpec:
    """A lead-agent node spec, for `crew.add(Agent("support-agent"))`-style use.
    Its `members` must each name an agent (`Member(...)`)."""
    if not agent_id:
        raise AuthoringError("the crew lead needs an agent_id")
    _check_members(params.get("members"))
    return node("tamtree.agent", name=name or "lead", agent_id=agent_id, **params)
