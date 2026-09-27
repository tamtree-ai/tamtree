"""`.compile()` — turn a builder graph into a canonical §17.10 `FlowDefinition`.

Discipline (DP-B guardrails): the compiler **computes** stable node ids and the
topological order, then **reuses** the engine's single validation function
(`validate_flow`) and deterministic ordering (`compute_execution_order`) — it
never reimplements validation. Same source + same manifests ⇒ byte-identical
YAML (stable ids, stable ordering), so compiled artifacts diff cleanly in review
and Git-sync, and CI can assert `compile && git diff --exit-code`.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import TYPE_CHECKING, Literal

import yaml
from tamtree_engine.graph import compute_execution_order, validate_flow
from tamtree_kernel import (
    Connection,
    FlowDefinition,
    NodeInstance,
    NodeSettings,
    PluginRegistry,
    ResourceEnvelope,
    ResourceMeta,
)

if TYPE_CHECKING:
    from tamtree_plugin_sdk import NodeManifest

    from tamtree_authoring.builders import NodeSpec, _Edge, _FlowBuilder

# Horizontal spacing for the auto-layout; y stays 0 so the compiled positions are
# a deterministic function of declaration order (the layout is cosmetic — the
# canvas re-lays-out on open).
_X_STEP = 220.0


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "node"


def _assign_id(spec: NodeSpec, taken: set[str]) -> str:
    base = _slugify(spec.name or spec.type.rsplit(".", 1)[-1])
    slug, counter = base, 2
    while slug in taken:
        slug = f"{base}-{counter}"
        counter += 1
    taken.add(slug)
    return slug


def _manifests(registry: PluginRegistry | None) -> Mapping[str, NodeManifest]:
    if registry is None:
        registry = PluginRegistry()
        registry.discover()
    return {name: impl.manifest for name, impl in registry.nodes().items()}


def compile_flow(
    builder: _FlowBuilder, *, registry: PluginRegistry | None = None
) -> FlowDefinition:
    """Compile a `Pipeline`/`Crew` builder to a validated `FlowDefinition`.

    Node ids come from each node's name/type (slugified, collision-suffixed);
    `type_version` is pinned from the manifest the node compiled against (B5);
    `nodes_in_order` is the engine's deterministic topological order; the result
    passes `validate_flow` — an invalid graph raises `FlowValidationError` (the
    validator's error), never a compiler-specific one.
    """
    manifests = _manifests(registry)

    taken: set[str] = set()
    id_by_spec: dict[int, str] = {}
    instances: list[NodeInstance] = []
    for index, spec in enumerate(builder._nodes):
        node_id = _assign_id(spec, taken)
        id_by_spec[id(spec)] = node_id
        manifest = manifests.get(spec.type)
        type_version = manifest.version if manifest is not None else 1
        instances.append(
            NodeInstance(
                id=node_id,
                type=spec.type,
                type_version=type_version,
                params=dict(spec.params),
                position=(index * _X_STEP, 0.0),
                settings=NodeSettings.model_validate(spec.settings),
                credentials=dict(spec.credentials),
            )
        )

    connections = [
        Connection(
            from_node=id_by_spec[id(edge.from_node)],
            from_port=edge.from_port,
            to_node=id_by_spec[id(edge.to_node)],
            to_port=edge.to_port,
        )
        for edge in _edges(builder)
    ]

    # Build once with declaration order, compute the real topological order, then
    # finalize — FlowDefinition requires nodes_in_order at construction.
    declared_order = [inst.id for inst in instances]
    draft = FlowDefinition(
        flow_type=builder.flow_type,  # type: ignore[arg-type]
        nodes=instances,
        connections=connections,
        nodes_in_order=declared_order,
    )
    order = compute_execution_order(draft, manifests)
    definition = draft.model_copy(update={"nodes_in_order": order})

    validate_flow(definition, manifests)
    return definition


def _edges(builder: _FlowBuilder) -> list[_Edge]:
    return builder._edges


def to_flow_resource(
    definition: FlowDefinition,
    *,
    name: str,
    display_name: str | None = None,
    managed_by: Literal["code"] | None = None,
) -> ResourceEnvelope:
    """Wrap a compiled definition in the §17.10 `kind: Flow` resource envelope —
    the same shape Git sync and template packages serialize. `managed_by="code"`
    stamps the flow's provenance (B4) so the studio guards hand-edits."""
    return ResourceEnvelope(
        kind="Flow",
        metadata=ResourceMeta(name=name, display_name=display_name, managed_by=managed_by),
        spec=definition.model_dump(),
    )


def to_yaml(
    definition: FlowDefinition,
    *,
    name: str,
    display_name: str | None = None,
    managed_by: Literal["code"] | None = None,
) -> str:
    """Canonical YAML for a compiled flow — byte-identical to the editor/Git-sync
    serialization of the same resource (`safe_dump`, field order preserved)."""
    resource = to_flow_resource(
        definition, name=name, display_name=display_name, managed_by=managed_by
    )
    return yaml.safe_dump(resource.model_dump(by_alias=True, exclude_none=True), sort_keys=False)
