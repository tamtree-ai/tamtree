"""WS1 graph model: FlowDefinition validation (topology, cycles, port types)
and the ExecutionPlan the PipelineWorkflow walks (§6.3).

One validation function serves editor save, publish, Git-sync pull, template
import, and `tamtree validate` identically (§17.10). Manifests arrive as a
plain mapping so the kernel never imports a concrete node package (§20.2
rule 4) — at runtime the caller resolves them via the plugin registry.

Execution sequencing runs over *data* edges only (ports of type `main` /
`error`); `ai_*` ports are cluster attachments (WS5), not sequence edges.
"""

import json
import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal

from tamtree_kernel import Connection, FlowDefinition, NodeInstance, VariableSpec
from tamtree_kernel.errors import ErrorRecord, category_of
from tamtree_plugin_sdk import NodeManifest, ParamField, PortSpec

__all__ = [
    "ExecutionPlan",
    "FlowValidationError",
    "RunScope",
    "ScopedPlan",
    "SideEffectMode",
    "StepOutcome",
    "StepSource",
    "ValidationIssue",
    "blocked_step_message",
    "check_crew_agents",
    "check_step_params",
    "check_step_timeouts",
    "coerce_variable",
    "coerce_variable_updates",
    "compute_execution_order",
    "data_edges",
    "node_refs",
    "partial_run_nodes",
    "pin_output_doc",
    "scoped_plan",
    "side_effect_mode",
    "upstream_to_run",
    "validate_flow",
]

_DATA_PORT_TYPES = frozenset({"main", "error"})
# `$node("settings")` / `$node('if_1', 'true')`: the step name a param reads.
_NODE_REF_RE = re.compile(r"""\$node\(\s*(["'])(.+?)\1""")
_ON_ERROR_PORT = "error"

# WS5 crew topology (§17.10): a crew runs its single lead Agent through the
# harness (§6.5); every other step is either a cluster attachment (`ai_sub`) or
# dead. The lead's node *type* is caller-supplied policy (`crew_lead_types`), so
# the kernel names no concrete plugin node (§20.2 rule 4) — the server passes
# the real Agent type, the graph tests pass their synthetic one. Keying on type
# (not `ai_root` kind) is what stops a single-call `ai_root` step — LLM
# Chat/Classify/Extract/Embed — from being silently taken as the root by
# `load_crew`, which matches on kind alone.
DEFAULT_CREW_LEAD_TYPES = frozenset({"tamtree.agent"})
_CREW_NO_LEAD = "add an Agent to this crew — a crew runs its lead agent"
_CREW_SECOND_LEAD = "a crew has one lead — remove or merge this second Agent"
_CREW_TRIGGER = "crews start from conversations (chat, API), not triggers — remove this step"
_CREW_DEAD_STEP = "this step will never run — a crew runs its lead agent, not steps"
# The plus is fullwidth on purpose: it is the agent picker's own label.
_CREW_LEAD_NO_AGENT = "pick the agent that leads this crew — or create one with ＋ New agent"  # noqa: RUF001
_CREW_AGENT_MISSING = "workflow.crew_agent_missing"

# Phase 6 workflow variables (§6.7 `$vars`). Like the crew lead types above, the
# writer's node *type* is caller-supplied policy so the kernel imports no
# concrete node package (§20.2 rule 4) — and for the same reason the param it
# writes through is named here as a string rather than read off a manifest,
# which has no vocabulary for "the keys of this object are variable names".
DEFAULT_VARIABLE_WRITER_TYPES = frozenset({"tamtree.set_variable"})
_VARIABLE_ASSIGNMENTS_PARAM = "assignments"

# §WS2 Loop, same caller-supplied-policy shape as the two sets above. A loop
# runs its body under a `{node}:{k}.` step prefix (D-L5), and `MAX_NESTING_DEPTH`
# counts dots in that prefix — so a loop node whose *own* id carried a dot or a
# colon would forge a nesting level and slip the depth guard. The frontend's
# generated ids already match this; the rule fences hand-authored JSON.
DEFAULT_LOOP_TYPES = frozenset({"tamtree.loop"})
DEFAULT_RETURN_TYPES = frozenset({"tamtree.return"})
DEFAULT_SUBWORKFLOW_TRIGGER_TYPES = frozenset({"tamtree.subworkflow_trigger"})
_RETURN_OUTSIDE_BODY = (
    "Return only ends a sub-workflow or loop body — this flow has no Sub-workflow Trigger"
)
_LOOP_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
# Digest: the release rule is `min(last + quiet, first + max_wait)`, so a
# `max_wait` under the quiet period silently makes the quiet period dead. Same
# caller-supplied-policy shape as the sets above.
DEFAULT_DIGEST_TRIGGER_TYPES = frozenset({"tamtree.digest_trigger"})
DEFAULT_DIGEST_ADD_TYPES = frozenset({"tamtree.digest_add"})
_DIGEST_WAIT_UNDER_QUIET = "'Wait at most' must be at least the quiet period"
_DIGEST_ADD_NO_DIGEST = "choose the digest to add items to"
# `json` is deliberately absent: it is the escape hatch for a list, an object or
# anything else that survived JSON parsing, so there is nothing to check.
_VARIABLE_TYPES: dict[str, tuple[type, ...]] = {
    "string": (str,),
    "number": (int, float),
    "boolean": (bool,),
}


@dataclass(frozen=True)
class ValidationIssue:
    """One defect, anchored to the node it concerns (accept: node id + reason).

    `code` and `field` are the T4.1 taxonomy coordinates: an issue is an
    `ErrorRecord` waiting to be rendered, so the editor highlights a failed
    publish exactly the way it highlights a failed run. Structural defects are
    `workflow.invalid_definition` by default — that is what almost every rule
    here reports; a rule with a more specific code says so.
    """

    message: str
    node_id: str | None = None
    code: str = "workflow.invalid_definition"
    field: str | None = None

    def __str__(self) -> str:
        return f"node {self.node_id!r}: {self.message}" if self.node_id else self.message

    def to_error_record(self) -> ErrorRecord:
        """The §6.14 shape of this issue — one vocabulary for publish and run."""
        return ErrorRecord(
            code=self.code,
            category=category_of(self.code),
            message=self.message,
            node_id=self.node_id,
            field=self.field,
        )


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


def check_step_params(node: NodeInstance, manifest: NodeManifest) -> list[ValidationIssue]:
    """The rules a step's stored settings must meet on their own: each param
    declared by the manifest, within its `max_value`, in no refused
    combination. Also how a test case's kept settings are checked against the
    workflow they will run in (test-case-configuration K3)."""
    issues: list[ValidationIssue] = []
    declared_params = {param.name for param in manifest.params}
    for key in node.params:
        if key not in declared_params:
            issues.append(
                ValidationIssue(
                    f"param {key!r} is not declared by manifest {node.type!r}",
                    node_id=node.id,
                    field=key,
                )
            )
    for param in manifest.params:
        issue = _over_max_value(node, param)
        if issue is not None:
            issues.append(issue)
    issues.extend(_violated_constraints(node, manifest))
    return issues


def _check_node(node: NodeInstance, manifest: NodeManifest) -> list[ValidationIssue]:
    issues = check_step_params(node, manifest)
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
                    field=requirement.type,
                )
            )
    return issues


def _violated_constraints(node: NodeInstance, manifest: NodeManifest) -> list[ValidationIssue]:
    """§17.2 `ParamConstraint`: stored combinations the node refuses. A param
    left unset counts as its default; an `{{ }}` expression is unknown until
    the run, so it never matches (the node re-checks when it runs)."""
    defaults = {param.name: param.default for param in manifest.params}
    issues: list[ValidationIssue] = []
    for constraint in manifest.constraints:
        matched = True
        for name, values in constraint.when.items():
            value = node.params.get(name, defaults.get(name))
            if (isinstance(value, str) and "{{" in value) or value not in values:
                matched = False
                break
        if matched:
            issues.append(
                ValidationIssue(
                    constraint.message, node_id=node.id, field=next(iter(constraint.when))
                )
            )
    return issues


def _over_max_value(node: NodeInstance, param: ParamField) -> ValidationIssue | None:
    """A stored number above the param's declared `max_value`. Only a literal
    is checked — an expression (or a numeric string the node coerces later) has
    no value until the run, and the node re-checks there."""
    value = node.params.get(param.name)
    if param.max_value is None or isinstance(value, bool) or not isinstance(value, int | float):
        return None
    if value <= param.max_value:
        return None
    limit = f"{param.max_value:g}"
    return ValidationIssue(
        f"{param.label} is {value:g}; the most this step allows is {limit}",
        node_id=node.id,
        field=param.name,
    )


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


RunScope = Literal["flow", "step", "from"]
"""Step Workbench 1.2: what a run covers. `flow` is the whole flow from the
trigger; `step` is one step plus whatever upstream must run to feed it, with
nothing downstream; `from` is a step and everything downstream ("Continue from
here", the old "Run from here")."""


def upstream_to_run(
    definition: FlowDefinition,
    manifests: Mapping[str, NodeManifest],
    start_node_id: str,
    *,
    covered: Collection[str] | None = None,
    scope: RunScope = "from",
) -> set[str]:
    """The steps a "run from node X" runs *before* X: every upstream step over
    data edges with no pinned output, walked back from the partial subgraph's
    boundary and stopping at pinned steps (their pins are the data).

    The editor's "Run from here" means "test this step". Refusing it because
    an earlier step has never produced data told the author to run the whole
    workflow and pin outputs first, a chore the engine can do itself. An
    unpinned trigger is one of these too: it has no inputs and passes through
    the request's input, or one empty item. With every pin in place the set is
    empty and the run is the old partial run exactly.

    `covered` (Step Workbench 1.2/1.3) widens "pinned" to every step whose
    output is already known: pins, a test case's mocks, a past run's recorded
    outputs. `scope="step"` walks back from X's own sources rather than from
    the boundary of X and its downstream, since nothing downstream runs.

    A `$node("Y")` reference in a step's params counts as an edge from Y
    (`node_refs`), so a referenced step is covered or run like a wired one."""
    stops = set(covered) if covered is not None else set(definition.pinned_data)
    stops = {node_id for node_id in stops if node_id != start_node_id}
    downstream, wired_boundary = partial_run_nodes(definition, manifests, start_node_id)
    if scope == "step":
        included = {start_node_id}
        boundary = {
            edge.from_node
            for edge in data_edges(definition, manifests)
            if edge.to_node == start_node_id and edge.from_node != start_node_id
        }
    else:
        included, boundary = downstream, set(wired_boundary)
    # A step reads what it is wired to *and* every step its params name with
    # `$node("…")`. The second kind used to be invisible here: a mock or a pin
    # cut the walk, a step only referenced beyond the cut was skipped, and the
    # run failed with `unknown node 'settings'` on a reference that resolves
    # fine in a whole-flow run. A reference into the start step's own
    # downstream is never a source (it cannot have run before the start).
    incoming: dict[str, list[str]] = {}
    for edge in data_edges(definition, manifests):
        incoming.setdefault(edge.to_node, []).append(edge.from_node)
    known = {node.id for node in definition.nodes}
    for node in definition.nodes:
        for ref in sorted(node_refs(node.params) & known):
            if ref != node.id and ref not in downstream:
                incoming.setdefault(node.id, []).append(ref)
    for node_id in included:
        boundary |= {ref for ref in incoming.get(node_id, []) if ref not in included}
    upstream: set[str] = set()
    frontier = [node_id for node_id in boundary if node_id not in stops]
    while frontier:
        node_id = frontier.pop()
        if node_id in upstream or node_id in included:
            continue
        upstream.add(node_id)
        frontier.extend(source for source in incoming.get(node_id, []) if source not in stops)
    return upstream


def node_refs(value: object) -> set[str]:
    """The step names `value` reads with `$node("…")`, walked through nested
    params. A textual scan, so a reference inside a string that is never
    evaluated still counts: running one step too many beats skipping one a
    step needs."""
    if isinstance(value, str):
        return {match.group(2) for match in _NODE_REF_RE.finditer(value)}
    if isinstance(value, Mapping):
        return set().union(*(node_refs(item) for item in value.values()))
    if isinstance(value, list | tuple):
        return set().union(*(node_refs(item) for item in value))
    return set()


StepSource = Literal["run", "pinned", "mocked", "recorded", "skipped", "stopped"]
"""How one step gets its output in a scoped run: it executes (`run`), its pin
is the output (`pinned`), a test case's mock is (`mocked`), a past run's
recorded output is (`recorded`), it is outside the scope (`skipped`), or the
run ends cleanly before reaching it (`stopped`, resume-plan R4)."""


@dataclass(frozen=True)
class ScopedPlan:
    """The step-level answer to "what will this run do", shared by the engine's
    `load_execution_plan` and the studio's run-plan preflight so the two never
    disagree. `executes` is every step that runs; `sources` names, for every
    step in the flow, how it gets its output."""

    executes: frozenset[str]
    sources: Mapping[str, StepSource]

    def precompleted(self) -> list[str]:
        return [
            node_id
            for node_id, source in self.sources.items()
            if source in ("pinned", "mocked", "recorded")
        ]


def scoped_plan(
    definition: FlowDefinition,
    manifests: Mapping[str, NodeManifest],
    *,
    scope: RunScope,
    start_node_id: str | None,
    mocked: Collection[str] = (),
    recorded: Collection[str] = (),
    rerun: Collection[str] = (),
    stop_before: Collection[str] = (),
) -> ScopedPlan:
    """Which steps run and where every other step's output comes from.

    Precedence, highest first: the scope's start step always runs (that is
    what was asked for); a mock is the output (a test case said so); a pin is
    (the author said so); a past run's recorded output is (Test with a run).
    A whole-flow run never precompletes a trigger from a pin: the trigger's
    pin is the run's input and rides the request instead (see
    `load_execution_plan`). A mock on a trigger is different: a test case
    supplies trigger items through `fixture.trigger`, never as a mock, so a
    mocked trigger is still honoured as written.

    resume-plan R4: `rerun` names steps the author chose to run although
    something else (a recorded output, a pin, a mock) could stand in. They
    outrank everything but the start, and their own unknown upstream runs
    with them. Covered steps downstream of one stay covered: re-running
    Settings does not re-run the Render input whose recording the author kept.
    `stop_before` ends the run cleanly before a step: it does not run, nor
    does any step every one of whose wired sources is stopped. The start step
    is never stopped."""
    node_ids = [node.id for node in definition.nodes]
    rerun_set = set(rerun) - {start_node_id}
    pinned = {node_id for node_id in definition.pinned_data if definition.pinned_data[node_id]}
    mocked_set = set(mocked)
    recorded_set = set(recorded)
    triggers = {
        node.id
        for node in definition.nodes
        if (manifest := manifests.get(node.type)) is not None and manifest.kind == "trigger"
    }

    # The start step and everything downstream of it: a past run's record never
    # stands in here (that is what is being re-run), and in `step` scope none
    # of it but the start is touched at all.
    downstream: set[str] = set()
    if start_node_id is not None and scope != "flow":
        downstream, _ = partial_run_nodes(definition, manifests, start_node_id)

    def known(node_id: str) -> StepSource | None:
        if node_id == start_node_id or node_id in rerun_set:
            return None
        if scope == "step" and node_id in downstream:
            return None
        if node_id in mocked_set:
            return "mocked"
        if node_id in pinned and not (scope == "flow" and node_id in triggers):
            return "pinned"
        if node_id in recorded_set and scope != "flow" and node_id not in downstream:
            return "recorded"
        return None

    covered = {node_id for node_id in node_ids if known(node_id) is not None}
    if scope == "flow" or start_node_id is None:
        in_scope = set(node_ids)
    elif scope == "step":
        in_scope = {start_node_id} | upstream_to_run(
            definition, manifests, start_node_id, covered=covered, scope="step"
        )
    else:
        in_scope = downstream | upstream_to_run(
            definition, manifests, start_node_id, covered=covered, scope="from"
        )
    for node_id in sorted(rerun_set & set(node_ids)):
        in_scope |= {node_id} | upstream_to_run(
            definition, manifests, node_id, covered=covered, scope="step"
        )
    stopped = _stopped(definition, manifests, set(stop_before), in_scope, covered, start_node_id)
    sources: dict[str, StepSource] = {}
    for node_id in node_ids:
        source = known(node_id)
        if source is not None:
            sources[node_id] = source
        elif node_id in stopped:
            sources[node_id] = "stopped"
        elif node_id in in_scope:
            sources[node_id] = "run"
        else:
            sources[node_id] = "skipped"
    executes = frozenset(node_id for node_id, source in sources.items() if source == "run")
    return ScopedPlan(executes=executes, sources=sources)


def _stopped(
    definition: FlowDefinition,
    manifests: Mapping[str, NodeManifest],
    stop_before: set[str],
    in_scope: set[str],
    covered: set[str],
    start_node_id: str | None,
) -> set[str]:
    """resume-plan R4: the steps a `stop_before` keeps from running. A stopped
    step, and every step that would run whose wired sources are all stopped:
    the workflow runs a step when any source emitted (`WorkflowPlan.should_run`),
    so a join with one live branch still runs, on that branch's items."""
    candidates = in_scope - covered - {start_node_id}
    stopped = stop_before & candidates
    if not stopped:
        return stopped
    incoming: dict[str, set[str]] = {}
    for edge in data_edges(definition, manifests):
        incoming.setdefault(edge.to_node, set()).add(edge.from_node)
    for node_id in definition.nodes_in_order:  # topological, validated (§17.10)
        sources = incoming.get(node_id)
        if node_id in candidates and sources and sources <= stopped:
            stopped.add(node_id)
    return stopped


def pin_output_doc(
    node_type: str, items: list[dict[str, object]]
) -> dict[str, list[dict[str, object]]]:
    """A pin as a step's output doc. A pin has no port: it lands on `main`,
    and on `true` too for an If (the happy path a run-from wants). A test
    case's mock names its port and is written as `{port: items}` instead."""
    if node_type == "tamtree.if":
        return {"true": items, "main": items}
    return {"main": items}


SideEffectMode = Literal["live", "dry_run", "blocked"]
"""How a side-effecting step runs (Step Workbench D8): for real, as a dry run
(builds its request, skips the call), or not at all."""


def side_effect_mode(
    node: NodeInstance,
    manifest: NodeManifest,
    *,
    guarded: bool,
    live: Collection[str] = (),
) -> SideEffectMode | None:
    """The side-effect guard for one step that is about to execute. `None` for
    a step that touches nothing outside Tamtree.

    `guarded` is true for a test: an eval case run (`simulate`) or an editor
    run in dry-run mode. Then a side-effecting step that is not in `live` runs
    as a dry run when its node supports one, and is otherwise refused before
    it executes. Unguarded (a published run, or an editor run whose author
    confirmed the live steps in the run plan) every step runs for real."""
    if not manifest.is_side_effecting(node.params):
        return None
    if not guarded or node.id in live:
        return "live"
    return "dry_run" if manifest.supports_dry_run else "blocked"


def blocked_step_message(node: NodeInstance, manifest: NodeManifest) -> str:
    return (
        f"{manifest.display_name} · {node.id} can't dry-run — mock it in this test case"
        " or allow it to run."
    )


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


def _variable_type_matches(declared: str, value: object) -> bool:
    expected = _VARIABLE_TYPES.get(declared)
    if expected is None:  # "json" — anything goes
        return True
    # A bool is an int in Python and would sail through a `number` declaration;
    # a flag stored in a counter is exactly the confusion this check is for.
    if declared == "number" and isinstance(value, bool):
        return False
    return isinstance(value, expected)


def coerce_variable(name: str, declared: str, value: object) -> object:
    """One variable write, checked against its declared type (§6.7).

    Coercing rather than merely checking, because the value usually arrives
    from an expression over runtime data and JSON is careless about which side
    of the string boundary a number sits on: `{{ $json['count'] }}` over an API
    that answers `"42"` is the ordinary case, not the exotic one. What is
    *not* coerced is anything ambiguous — a non-numeric string is an error, not
    a zero, and truthiness never stands in for a boolean.

    Raises `ValueError`; the caller turns that into the step's failure."""
    if declared == "json" or value is None:
        return value  # json takes anything; None is "unset", legal for every type
    if declared == "string":
        return value if isinstance(value, str) else _json_text(value)
    if declared == "number":
        if isinstance(value, bool):  # a bool is an int in Python; refuse the confusion
            raise ValueError(f"variable {name!r} is declared as number but got a boolean")
        if isinstance(value, int | float):
            return value
        if isinstance(value, str):
            try:
                return float(value) if ("." in value or "e" in value.lower()) else int(value)
            except ValueError:
                raise ValueError(
                    f"variable {name!r} is declared as number but got {value!r}"
                ) from None
        raise ValueError(f"variable {name!r} is declared as number but got {type(value).__name__}")
    if declared == "boolean":
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.strip().lower() in ("true", "false"):
            return value.strip().lower() == "true"
        raise ValueError(f"variable {name!r} is declared as boolean but got {value!r}")
    return value


def _json_text(value: object) -> str:
    """A string variable's view of a non-string value. Lists and objects go
    through JSON so the result is re-readable, not Python's `repr`."""
    if isinstance(value, list | dict):
        return json.dumps(value, sort_keys=True)
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def coerce_variable_updates(
    specs: Sequence[VariableSpec], updates: Mapping[str, object]
) -> dict[str, object]:
    """Every write a step reported, checked against the flow's declarations.

    Runs in the activity rather than in the writing node, because the
    declarations live on the `FlowDefinition` and a node only ever sees its own
    params — and because the write seam is deliberately generic (D-V4), so this
    covers whatever writes next as well as `Set Variable`."""
    declared = {spec.name: spec.type for spec in specs}
    checked: dict[str, object] = {}
    for name, value in updates.items():
        if name not in declared:
            known = ", ".join(sorted(declared)) or "none"
            raise ValueError(f"variable {name!r} is not declared on this flow (declared: {known})")
        checked[name] = coerce_variable(name, declared[name], value)
    return checked


def _check_variables(
    definition: FlowDefinition, writer_types: frozenset[str]
) -> list[ValidationIssue]:
    """§6.7 `$vars`: declarations are consistent, and every write names one.

    Undeclared writes fail here — at save, in the editor — rather than
    resolving to nothing at 3am (D-V7). The read side is a lint in the editor
    instead: a `{{ $vars['typo'] }}` that blocked publishing would make a flow
    unsaveable mid-edit, and it already has a defined runtime meaning (`None`).

    The identifier shape of a name is enforced by `VariableSpec` itself, so a
    definition cannot reach here carrying one; duplicates and defaults cannot
    be, because neither is visible to a single spec."""
    issues: list[ValidationIssue] = []
    declared: dict[str, str] = {}
    for spec in definition.variables:
        if spec.name in declared:
            issues.append(ValidationIssue(f"variable {spec.name!r} is declared twice"))
            continue
        declared[spec.name] = spec.type
        if spec.default is not None and not _variable_type_matches(spec.type, spec.default):
            issues.append(
                ValidationIssue(
                    f"variable {spec.name!r} is declared as {spec.type} but its default "
                    f"is {type(spec.default).__name__}"
                )
            )

    for node in definition.nodes:
        if node.type not in writer_types:
            continue
        assignments = node.params.get(_VARIABLE_ASSIGNMENTS_PARAM)
        if not isinstance(assignments, dict):
            continue  # shape is the node's own business; only names are ours
        for name in assignments:
            if name not in declared:
                known = ", ".join(sorted(declared)) or "none yet"
                issues.append(
                    ValidationIssue(
                        f"variable {name!r} is not declared on this flow "
                        f"(declared: {known}) — add it in the flow's variables",
                        node_id=node.id,
                        field=_VARIABLE_ASSIGNMENTS_PARAM,
                    )
                )
    return issues


def _check_loops(definition: FlowDefinition, loop_types: frozenset[str]) -> list[ValidationIssue]:
    """§WS2 Loop: the three things a loop node must have before it can run.

    Publication of the body flow is *not* checked here — `load_execution_plan`
    resolves it at run time exactly as Run Sub-workflow does, and duplicating
    that would make a flow unsaveable while its body is still a draft."""
    issues: list[ValidationIssue] = []
    for node in definition.nodes:
        if node.type not in loop_types:
            continue
        if not _LOOP_ID_RE.match(node.id):
            issues.append(
                ValidationIssue(
                    "a loop step's id may use only letters, numbers, '-' and '_'",
                    node_id=node.id,
                )
            )
        if not str(node.params.get("flow_id") or "").strip():
            issues.append(
                ValidationIssue(
                    "pick the flow this loop runs each pass", node_id=node.id, field="flow_id"
                )
            )
        mode = str(node.params.get("mode") or "for_each")
        if mode == "while":
            if not str(node.params.get("condition") or "").strip():
                issues.append(
                    ValidationIssue(
                        "a loop that repeats while a condition holds needs that condition",
                        node_id=node.id,
                        field="condition",
                    )
                )
        else:
            raw = node.params.get("batch_size", 1)
            try:
                batch_size = int(float(raw)) if raw not in (None, "") else 1
            except (TypeError, ValueError):
                batch_size = 0
            if batch_size < 1:
                issues.append(
                    ValidationIssue(
                        "a loop must take at least one item per pass",
                        node_id=node.id,
                        field="batch_size",
                    )
                )
    return issues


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
        # The one publish-time defect the taxonomy already had a code for: a
        # crew with no Agent root is exactly what `load_crew` raises
        # `workflow.missing_agent_root` for at run time (activities/crew.py).
        issues.append(ValidationIssue(_CREW_NO_LEAD, code="workflow.missing_agent_root"))
    else:
        for extra in leads[1:]:
            issues.append(ValidationIssue(_CREW_SECOND_LEAD, node_id=extra))
    return issues


def _check_digests(
    definition: FlowDefinition,
    digest_trigger_types: frozenset[str],
    digest_add_types: frozenset[str],
) -> list[ValidationIssue]:
    """An Add to Digest step names its digest, and a Digest Trigger's
    `max_wait_seconds` is at least its `quiet_seconds`.

    Both are literal-only, so a stored value is the value — but an unset one
    takes the manifest default, which this layer does not read, and a garbled
    one is activation's to refuse with its own sentence. Only two real numbers
    in the wrong order are this rule's business."""
    issues: list[ValidationIssue] = []
    for node in definition.nodes:
        if node.type in digest_add_types:
            digest = node.params.get("digest")
            if not isinstance(digest, str) or not digest.strip():
                issues.append(
                    ValidationIssue(_DIGEST_ADD_NO_DIGEST, node_id=node.id, field="digest")
                )
            continue
        if node.type not in digest_trigger_types:
            continue
        quiet, max_wait = node.params.get("quiet_seconds"), node.params.get("max_wait_seconds")
        numbers = (int, float)
        if (
            isinstance(quiet, numbers)
            and isinstance(max_wait, numbers)
            and not isinstance(quiet, bool)
            and not isinstance(max_wait, bool)
            and max_wait < quiet
        ):
            issues.append(
                ValidationIssue(_DIGEST_WAIT_UNDER_QUIET, node_id=node.id, field="max_wait_seconds")
            )
    return issues


def _check_returns(
    definition: FlowDefinition,
    return_types: frozenset[str],
    subworkflow_trigger_types: frozenset[str],
) -> list[ValidationIssue]:
    """A Return step belongs to a callable body and nowhere else.

    Its whole job is to tell a *caller* what this pass produced, so in a flow
    with no Sub-workflow Trigger there is nobody to tell — the step would run,
    stamp an envelope nothing ever reads, and quietly imply a contract the flow
    does not have. Refused at save rather than ignored at run time, because an
    author who reached for it has a wrong mental model worth correcting.

    Several Return steps in one body stay legal: they are ordinarily the tails
    of an If, and only the branch that actually runs writes an output doc."""
    if not any(node.type in return_types for node in definition.nodes):
        return []
    if any(node.type in subworkflow_trigger_types for node in definition.nodes):
        return []
    return [
        ValidationIssue(_RETURN_OUTSIDE_BODY, node_id=node.id)
        for node in definition.nodes
        if node.type in return_types
    ]


def _member_label(member: dict[str, object], index: int) -> str:
    name = member.get("name")
    return name.strip() if isinstance(name, str) and name.strip() else f"Member {index + 1}"


def check_crew_agents(
    definition: FlowDefinition,
    crew_lead_types: frozenset[str] = DEFAULT_CREW_LEAD_TYPES,
) -> list[ValidationIssue]:
    """LA2: every agent in a crew is a workspace agent — the lead's `agent_id`
    and each member's are set.

    Publish only, like `check_step_timeouts`, and not part of `validate_flow`:
    a crew is saved and test-run halfway built (its lead picked last), and a
    version pinned before the LA1 migration must keep running — the harness
    still reads an inline lead or member (D12). A member is pointed at as
    `members[i]` on the lead, the way agent pins name one."""
    if definition.flow_type != "crew":
        return []
    issues: list[ValidationIssue] = []
    for node in definition.nodes:
        if node.type not in crew_lead_types:
            continue
        if not str(node.params.get("agent_id") or "").strip():
            issues.append(
                ValidationIssue(
                    _CREW_LEAD_NO_AGENT,
                    node_id=node.id,
                    code=_CREW_AGENT_MISSING,
                    field="agent_id",
                )
            )
        members = node.params.get("members")
        for index, member in enumerate(members if isinstance(members, list) else []):
            if not isinstance(member, dict) or str(member.get("agent_id") or "").strip():
                continue
            issues.append(
                ValidationIssue(
                    f"{_member_label(member, index)} needs an agent — pick one or create one",
                    node_id=node.id,
                    code=_CREW_AGENT_MISSING,
                    field=f"members[{index}]",
                )
            )
    return issues


def check_step_timeouts(definition: FlowDefinition, ceiling: int) -> list[ValidationIssue]:
    """L1: a step's `timeout_s` must be positive and at most `ceiling`.

    Not part of `validate_flow`, which also gates a stored flow at run time: a
    flow saved before the ceiling existed must keep running (the engine clamps
    it), so only the save and publish paths refuse."""
    return [
        ValidationIssue(
            f"step timeout must be between 1 and {ceiling} seconds",
            node_id=node.id,
            field="timeout_s",
        )
        for node in definition.nodes
        if node.settings.timeout_s is not None and not 0 < node.settings.timeout_s <= ceiling
    ]


def validate_flow(
    definition: FlowDefinition,
    manifests: Mapping[str, NodeManifest],
    *,
    crew_lead_types: frozenset[str] = DEFAULT_CREW_LEAD_TYPES,
    variable_writer_types: frozenset[str] = DEFAULT_VARIABLE_WRITER_TYPES,
    loop_types: frozenset[str] = DEFAULT_LOOP_TYPES,
    return_types: frozenset[str] = DEFAULT_RETURN_TYPES,
    subworkflow_trigger_types: frozenset[str] = DEFAULT_SUBWORKFLOW_TRIGGER_TYPES,
    digest_trigger_types: frozenset[str] = DEFAULT_DIGEST_TRIGGER_TYPES,
    digest_add_types: frozenset[str] = DEFAULT_DIGEST_ADD_TYPES,
) -> None:
    """The §17.10 validation function. Collects every defect, then raises one
    FlowValidationError whose issues each carry node id + reason. A `crew` flow
    additionally gets the WS5 crew topology rules (`_check_crew`); a `pipeline`
    is validated exactly as before (`tamtree.agent` as a single-call step and
    `tamtree.crew` as a step both stay legal). Both flow types get the §6.7
    variable rules (`_check_variables`) — a crew declares none today, and an
    empty list has nothing to say — and the §WS2 Loop rules (`_check_loops`),
    which say nothing about a flow carrying no loop."""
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

    issues.extend(_check_variables(definition, variable_writer_types))
    issues.extend(_check_loops(definition, loop_types))
    issues.extend(_check_returns(definition, return_types, subworkflow_trigger_types))
    issues.extend(_check_digests(definition, digest_trigger_types, digest_add_types))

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
