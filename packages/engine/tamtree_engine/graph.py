"""WS1 graph model: FlowDefinition validation (topology, cycles, port types)
and the ExecutionPlan the PipelineWorkflow walks (§6.3).

One validation function serves editor save, publish, Git-sync pull, template
import, and `tamtree validate` identically (§17.10). Manifests arrive as a
plain mapping so the kernel never imports a concrete node package (§20.2
rule 4) — at runtime the caller resolves them via the plugin registry.

Execution sequencing runs over *data* edges only (ports of type `main` /
`error`); `ai_*` ports are cluster attachments (WS5), not sequence edges.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from tamtree_sdk import Connection, FlowDefinition, NodeInstance, NodeManifest, PortSpec

__all__ = [
    "ExecutionPlan",
    "FlowValidationError",
    "StepOutcome",
    "ValidationIssue",
    "compute_execution_order",
    "data_edges",
    "partial_run_nodes",
    "validate_flow",
]

_DATA_PORT_TYPES = frozenset({"main", "error"})
_ON_ERROR_PORT = "error"

# WS5 crew topology (§17.10): a crew runs its single lead Agent through the
# harness (§6.5); every other step is either a cluster attachment (`ai_sub`) or
# dead. The lead's node *type* is caller-supplied policy (`crew_lead_types`), so
# the kernel names no concrete plugin node (§20.2 rule 4) — the server passes
# the real Agent type, the graph tests pass their synthetic one. Keying on type
# (not `ai_root` kind) is what stops a single-call `ai_root` step — LLM
# Chat/Classify/Extract/Embed — from being silently taken as the root by
# `load_crew`, which matches on kind alone.
_DEFAULT_CREW_LEAD_TYPES = frozenset({"tamtree.agent"})
_CREW_NO_LEAD = "add an Agent to this crew — a crew runs its lead agent"
_CREW_SECOND_LEAD = "a crew has one lead — remove or merge this second Agent"
_CREW_TRIGGER = "crews start from conversations (chat, API), not triggers — remove this step"
_CREW_DEAD_STEP = "this step will never run — a crew runs its lead agent, not steps"


@dataclass(frozen=True)
class ValidationIssue:
    """One defect, anchored to the node it concerns (accept: node id + reason)."""

    message: str
    node_id: str | None = None

    def __str__(self) -> str:
        return f"node {self.node_id!r}: {self.message}" if self.node_id else self.message


class FlowValidationError(ValueError):
    def __init__(self, issues: list[ValidationIssue]) -> None:
        self.issues = issues
        super().__init__("; ".join(str(issue) for issue in issues))


@dataclass(frozen=True)
class StepOutcome:
    """The slice of a StepResult the plan needs: which output ports emitted
    items. Failed-and-routed steps emit on the `error` port; pruned/failed
    steps emit nothing."""

    status: str
    emitted_ports: frozenset[str] = field(default_factory=frozenset)


def _port(specs: list[PortSpec], name: str) -> PortSpec | None:
    return next((spec for spec in specs if spec.name == name), None)


def _is_data_edge(
    connection: Connection,
    manifests: Mapping[str, NodeManifest],
    nodes: Mapping[str, NodeInstance],
) -> bool:
    """True when the connection sequences execution (main/error ports on both
    ends); unknown types/ports count as data so their errors still surface."""
    source = nodes.get(connection.from_node)
    manifest = manifests.get(source.type) if source else None
    spec = _port(manifest.outputs, connection.from_port) if manifest else None
    return spec is None or spec.type in _DATA_PORT_TYPES


def _check_connection(
    connection: Connection,
    manifests: Mapping[str, NodeManifest],
    nodes: Mapping[str, NodeInstance],
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    ends = (
        (connection.from_node, connection.from_port, "outputs", "output"),
        (connection.to_node, connection.to_port, "inputs", "input"),
    )
    specs: dict[str, PortSpec | None] = {}
    for node_id, port, attr, label in ends:
        node = nodes.get(node_id)
        if node is None:
            issues.append(ValidationIssue(f"connection references unknown node {node_id!r}"))
            continue
        manifest = manifests.get(node.type)
        if manifest is None:
            continue  # unknown node type already reported per-node
        spec = _port(getattr(manifest, attr), port)
        if spec is None:
            issues.append(
                ValidationIssue(
                    f"{label} port {port!r} is not declared by manifest {node.type!r}",
                    node_id=node_id,
                )
            )
        specs[label] = spec
    from_spec, to_spec = specs.get("output"), specs.get("input")
    if from_spec is not None and to_spec is not None:
        compatible = (
            from_spec.type in _DATA_PORT_TYPES and to_spec.type == "main"
            if from_spec.type in _DATA_PORT_TYPES or to_spec.type in _DATA_PORT_TYPES
            else from_spec.type == to_spec.type
        )
        if not compatible:
            issues.append(
                ValidationIssue(
                    f"port type mismatch: {connection.from_node}.{connection.from_port} "
                    f"({from_spec.type}) cannot connect to "
                    f"{connection.to_node}.{connection.to_port} ({to_spec.type})",
                    node_id=connection.to_node,
                )
            )
    return issues


def _check_node(node: NodeInstance, manifest: NodeManifest) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    declared_params = {param.name for param in manifest.params}
    for key in node.params:
        if key not in declared_params:
            issues.append(
                ValidationIssue(
                    f"param {key!r} is not declared by manifest {node.type!r}", node_id=node.id
                )
            )
    declared_credentials = {req.type for req in manifest.credentials}
    for credential_type in node.credentials:
        if credential_type not in declared_credentials:
            issues.append(
                ValidationIssue(
                    f"credential slot {credential_type!r} is not declared by "
                    f"manifest {node.type!r}",
                    node_id=node.id,
                )
            )
    for requirement in manifest.credentials:
        if requirement.required and requirement.type not in node.credentials:
            issues.append(
                ValidationIssue(
                    f"required credential slot {requirement.type!r} is unresolved",
                    node_id=node.id,
                )
            )
    return issues


def data_edges(
    definition: FlowDefinition, manifests: Mapping[str, NodeManifest]
) -> list[Connection]:
    nodes = {node.id: node for node in definition.nodes}
    return [
        connection
        for connection in definition.connections
        if connection.from_node in nodes
        and connection.to_node in nodes
        and _is_data_edge(connection, manifests, nodes)
    ]


def partial_run_nodes(
    definition: FlowDefinition,
    manifests: Mapping[str, NodeManifest],
    start_node_id: str,
) -> tuple[set[str], set[str]]:
    """ "Run from node X" (P3.4, WS1 partial execution): the set of nodes that
    execute — X and everything downstream over data edges — plus the boundary
    sources: outside nodes with a data edge into that set, whose outputs must
    come from pinned data because they will not run."""
    edges = data_edges(definition, manifests)
    outgoing: dict[str, list[str]] = {}
    for edge in edges:
        outgoing.setdefault(edge.from_node, []).append(edge.to_node)
    included = {start_node_id}
    frontier = [start_node_id]
    while frontier:
        for successor in outgoing.get(frontier.pop(), []):
            if successor not in included:
                included.add(successor)
                frontier.append(successor)
    boundary = {
        edge.from_node
        for edge in edges
        if edge.to_node in included and edge.from_node not in included
    }
    return included, boundary


def compute_execution_order(
    definition: FlowDefinition, manifests: Mapping[str, NodeManifest]
) -> list[str]:
    """Deterministic topological order over data edges: Kahn's algorithm with
    ties broken by node position in `nodes` (the editor's list order), so the
    same definition always yields the same order. Raises on cycles."""
    node_ids = [node.id for node in definition.nodes]
    indegree = dict.fromkeys(node_ids, 0)
    outgoing: dict[str, list[str]] = {node_id: [] for node_id in node_ids}
    for edge in data_edges(definition, manifests):
        outgoing[edge.from_node].append(edge.to_node)
        indegree[edge.to_node] += 1

    order: list[str] = []
    remaining = list(node_ids)
    while remaining:
        ready = next((node_id for node_id in remaining if indegree[node_id] == 0), None)
        if ready is None:
            cycle = sorted(remaining)
            raise FlowValidationError(
                [
                    ValidationIssue(
                        f"cycle through main ports involving nodes {cycle}", node_id=cycle[0]
                    )
                ]
            )
        remaining.remove(ready)
        order.append(ready)
        for successor in outgoing[ready]:
            indegree[successor] -= 1
    return order


def _check_crew(
    definition: FlowDefinition,
    manifests: Mapping[str, NodeManifest],
    crew_lead_types: frozenset[str],
) -> list[ValidationIssue]:
    """Crew topology rules (§17.10, WS5): exactly one lead Agent, no triggers,
    no dead steps. A lead is an `ai_root` node whose type the caller names in
    `crew_lead_types`; `ai_sub` cluster attachments on the lead stay legal.
    Nodes with an unknown manifest are left to the per-node unknown-type issue
    so a single defect is not double-reported."""
    issues: list[ValidationIssue] = []
    leads: list[str] = []
    for node in definition.nodes:
        manifest = manifests.get(node.type)
        if manifest is None:
            continue  # unknown node type already reported per-node
        if manifest.kind == "ai_root" and node.type in crew_lead_types:
            leads.append(node.id)
        elif manifest.kind == "trigger":
            issues.append(ValidationIssue(_CREW_TRIGGER, node_id=node.id))
        elif manifest.kind == "ai_sub":
            continue  # a cluster attachment on the lead — legal
        else:
            # An action, or a single-call `ai_root` step (LLM Chat/Classify/
            # Extract/Embed) that is not the crew lead — it never runs.
            issues.append(ValidationIssue(_CREW_DEAD_STEP, node_id=node.id))
    if not leads:
        issues.append(ValidationIssue(_CREW_NO_LEAD))
    else:
        for extra in leads[1:]:
            issues.append(ValidationIssue(_CREW_SECOND_LEAD, node_id=extra))
    return issues


def validate_flow(
    definition: FlowDefinition,
    manifests: Mapping[str, NodeManifest],
    *,
    crew_lead_types: frozenset[str] = _DEFAULT_CREW_LEAD_TYPES,
) -> None:
    """The §17.10 validation function. Collects every defect, then raises one
    FlowValidationError whose issues each carry node id + reason. A `crew` flow
    additionally gets the WS5 crew topology rules (`_check_crew`); a `pipeline`
    is validated exactly as before (`tamtree.agent` as a single-call step and
    `tamtree.crew` as a step both stay legal)."""
    issues: list[ValidationIssue] = []

    seen: set[str] = set()
    for node in definition.nodes:
        if node.id in seen:
            issues.append(ValidationIssue("duplicate node id", node_id=node.id))
        seen.add(node.id)
        manifest = manifests.get(node.type)
        if manifest is None:
            issues.append(ValidationIssue(f"unknown node type {node.type!r}", node_id=node.id))
        else:
            issues.extend(_check_node(node, manifest))

    nodes = {node.id: node for node in definition.nodes}
    for connection in definition.connections:
        issues.extend(_check_connection(connection, manifests, nodes))

    for pinned_id in definition.pinned_data:
        if pinned_id not in nodes:
            issues.append(
                ValidationIssue("pinned data references a node not in the flow", node_id=pinned_id)
            )

    declared = set(definition.nodes_in_order)
    if declared != seen or len(definition.nodes_in_order) != len(definition.nodes):
        missing, extra = sorted(seen - declared), sorted(declared - seen)
        issues.append(
            ValidationIssue(
                "nodes_in_order must cover every node exactly once"
                + (f"; missing {missing}" if missing else "")
                + (f"; unknown {extra}" if extra else "")
            )
        )
    else:
        position = {node_id: i for i, node_id in enumerate(definition.nodes_in_order)}
        try:
            for edge in data_edges(definition, manifests):
                if position[edge.from_node] >= position[edge.to_node]:
                    issues.append(
                        ValidationIssue(
                            f"nodes_in_order is not topological: {edge.from_node!r} must "
                            f"precede {edge.to_node!r}",
                            node_id=edge.to_node,
                        )
                    )
            compute_execution_order(definition, manifests)
        except FlowValidationError as error:
            issues.extend(error.issues)

    if definition.flow_type == "crew":
        issues.extend(_check_crew(definition, manifests, crew_lead_types))

    if issues:
        raise FlowValidationError(issues)


class ExecutionPlan:
    """What PipelineWorkflow walks (§6.3): the stored order plus branch
    pruning — a node runs when any incoming data edge's source emitted items
    on the connected port; sources with no incoming data edges always run."""

    def __init__(self, definition: FlowDefinition, manifests: Mapping[str, NodeManifest]) -> None:
        validate_flow(definition, manifests)
        self._nodes = {node.id: node for node in definition.nodes}
        self._order = list(definition.nodes_in_order)
        self._incoming: dict[str, list[Connection]] = {node.id: [] for node in definition.nodes}
        for edge in data_edges(definition, manifests):
            self._incoming[edge.to_node].append(edge)

    @property
    def nodes_in_order(self) -> list[NodeInstance]:
        return [self._nodes[node_id] for node_id in self._order]

    def node(self, node_id: str) -> NodeInstance:
        return self._nodes[node_id]

    def should_run(self, node_id: str, results: Mapping[str, StepOutcome]) -> bool:
        incoming = self._incoming[node_id]
        if not incoming:
            return True
        return any(
            (outcome := results.get(edge.from_node)) is not None
            and edge.from_port in outcome.emitted_ports
            for edge in incoming
        )

    def on_error(self, node_id: str) -> str:
        return self._nodes[node_id].settings.on_error

    @staticmethod
    def error_outcome() -> StepOutcome:
        """Outcome for a failed node whose on_error routes to the error port."""
        return StepOutcome(status="failed", emitted_ports=frozenset({_ON_ERROR_PORT}))
