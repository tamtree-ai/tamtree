"""Step Workbench 1.2/1.3: the run plan an editor run shows before it starts.

One planner (`tamtree_engine.scoped_plan`) decides which steps a scoped run
executes and where every other step's output comes from. The engine runs it in
`load_execution_plan`; this module runs the same function for the studio, so
the plan the editor shows on hover is the plan the engine executes.

`resolve_run_options` turns an editor request (a scope, a start step, "Test
with run #X") into the `RunOptions` doc the engine reads, filling in what only
the server can look up: which steps the source run recorded, and the `$vars`
snapshot to start from.
"""

from collections.abc import Callable, Collection, Mapping
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_engine import (
    RunOptions,
    ScopedPlan,
    StepMock,
    data_edges,
    node_refs,
    partial_run_nodes,
    scoped_plan,
    side_effect_mode,
    step_output_key,
)
from tamtree_engine.step_overrides import apply_step_overrides
from tamtree_kernel import FlowDefinition
from tamtree_plugin_sdk import NodeManifest

__all__ = [
    "PlanStepOut",
    "RecordedStep",
    "RunPlanError",
    "plan_steps",
    "recorded_facts",
    "recorded_steps",
    "resolve_run_options",
]


class RunPlanError(Exception):
    """A request the planner refuses. Callers turn it into their surface's
    `ApiError` (this module sits below `v1`, which imports it)."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code


PlanHow = Literal["run", "pinned", "mocked", "recorded", "skipped", "stopped"]

PlanSource = Literal["reuse", "case", "run", "send", "preview", "stop"]
"""resume-plan R5 (D7): the one source a run-plan row picks. `reuse` takes the
source run's recorded output; `case` the picked test case's pin or mock; `run`
executes a step with no outside effect; `send` executes one for real; `preview`
builds its request and sends nothing (the engine's dry run); `stop` ends the run
cleanly before it."""

#: A step whose last run took this long, or spent anything, is not re-run by
#: default after a change (D1): the author picks.
EXPENSIVE_MS = 5000


class PlanOptionOut(BaseModel):
    """One source a row could pick, and why not when it can't (D7: an absent
    option is named with its reason, so the menu explains itself)."""

    source: PlanSource
    available: bool
    reason: str | None = None


class PlanFieldChangeOut(BaseModel):
    """A field of the step changed since the source run (`params.quality`)."""

    path: str
    before: Any = None
    after: Any = None


class PlanCostOut(BaseModel):
    """What the step cost in the source run: what reusing it saves."""

    duration_ms: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0


class PlanStepOut(BaseModel):
    """One step of the run plan: how it gets its output in this run.

    `how` is the planner's answer (it runs; its pin, a test case's mock, or a
    past run's recorded output stands in; or it is outside the scope).
    `mode` is filled for steps that run and touch the outside world (1.5):
    `live` really sends, `dry_run` builds the request and skips the call,
    `blocked` fails before executing because it can do neither safely.

    Send plan S3: `target` is what a live send of the step reaches, from its
    node's optional `describe_target(params)` (`"POST api.example.com"`,
    `"s3://bucket"`), filled for side-effecting steps that run. `fed_by_dry_run`
    names the running `dry_run` steps that feed this one directly over a data
    edge: its input will be their placeholder, not a real response."""

    node_id: str
    node_type: str
    name: str
    how: PlanHow
    from_run_id: str | None = None
    side_effecting: bool = False
    mode: Literal["live", "dry_run", "blocked"] | None = None
    target: str | None = None
    fed_by_dry_run: list[str] = []
    # resume-plan R5: what the run panel's row needs. Empty or null when the
    # request names no source run, so a plain plan reads as before.
    options: list[PlanOptionOut] = []
    changed: list[PlanFieldChangeOut] = []
    input_changed: list[str] = []
    recorded_cost: PlanCostOut | None = None
    recorded_dry_run: bool | None = None
    default: PlanSource | None = None
    needs_choice: bool = False


class RecordedStep(BaseModel):
    """resume-plan R5: one step of the source run, as its rows recorded it."""

    cost: PlanCostOut
    dry_run: bool = False


TargetDescriber = Callable[[str, Mapping[str, Any]], str | None]
"""`(node_type, params) -> target`: a node's `describe_target`, looked up by the caller."""


def plan_steps(
    definition: FlowDefinition,
    manifests: Mapping[str, NodeManifest],
    plan: ScopedPlan,
    *,
    source_run_id: str | None = None,
    guarded: bool = False,
    live: Collection[str] = (),
    describe_target: TargetDescriber | None = None,
    start_node_id: str | None = None,
    ran_definition: FlowDefinition | None = None,
    recorded: Mapping[str, RecordedStep] | None = None,
    mocked: Collection[str] = (),
) -> list[PlanStepOut]:
    """The plan as the editor shows it, in the flow's execution order. A step
    that runs and touches the outside world carries its guard `mode` (1.5,
    the engine's `side_effect_mode`): what the editor names before it starts,
    and confirms when any step is `live`."""
    nodes = {node.id: node for node in definition.nodes}
    order = [node_id for node_id in definition.nodes_in_order if node_id in nodes] or list(nodes)
    modes: dict[str, str | None] = {}
    out: list[PlanStepOut] = []
    for node_id in order:
        node = nodes[node_id]
        manifest = manifests.get(node.type)
        how = plan.sources.get(node_id, "skipped")
        side_effecting = manifest is not None and manifest.is_side_effecting(node.params)
        mode = (
            side_effect_mode(node, manifest, guarded=guarded, live=live)
            if manifest is not None and how == "run"
            else None
        )
        modes[node_id] = mode
        target = (
            describe_target(node.type, node.params)
            if describe_target is not None and side_effecting and how == "run"
            else None
        )
        out.append(
            PlanStepOut(
                node_id=node_id,
                node_type=node.type,
                name=manifest.display_name if manifest is not None else node.type,
                how=how,
                from_run_id=source_run_id if how == "recorded" else None,
                side_effecting=side_effecting,
                mode=mode,
                target=target,
            )
        )
    feeders: dict[str, list[str]] = {}
    for connection in data_edges(definition, manifests):
        if modes.get(connection.from_node) == "dry_run":
            feeders.setdefault(connection.to_node, []).append(connection.from_node)
    for step in out:
        if step.how == "run" and step.node_id in feeders:
            step.fed_by_dry_run = sorted(set(feeders[step.node_id]))
    _plan_rows(
        definition,
        manifests,
        out,
        start_node_id=start_node_id,
        ran_definition=ran_definition,
        recorded=recorded or {},
        mocked=set(mocked),
    )
    return out


def _canonical(value: Any) -> Any:
    """The comparison form the editor's `changedSince` uses: key order is not
    behaviour, and empty, null and absent are one value."""
    if isinstance(value, list):
        return [_canonical(item) for item in value]
    if not isinstance(value, Mapping):
        return value
    out: dict[str, Any] = {}
    for key in sorted(value):
        inner = _canonical(value[key])
        if inner is None or (isinstance(inner, Mapping) and not inner):
            continue
        out[key] = inner
    return out


def _diff(before: Any, after: Any, path: str = "") -> list[PlanFieldChangeOut]:
    if isinstance(before, Mapping) and isinstance(after, Mapping):
        lines: list[PlanFieldChangeOut] = []
        for key in sorted(set(before) | set(after)):
            child = f"{path}.{key}" if path else str(key)
            lines.extend(_diff(before.get(key), after.get(key), child))
        return lines
    if before == after:
        return []
    return [PlanFieldChangeOut(path=path or "(value)", before=before, after=after)]


def field_changes(ran: Any, node: Any) -> list[PlanFieldChangeOut]:
    """What changed in one step since the run, field by field (`ran` absent:
    the step is new, every field is a change)."""

    def parts(instance: Any) -> Any:
        if instance is None:
            return {}
        dumped = instance.model_dump(mode="json", by_alias=True)
        return _canonical(
            {key: dumped.get(key) for key in ("type", "params", "settings", "credentials")}
        )

    return _diff(parts(ran), parts(node))


def _plan_rows(
    definition: FlowDefinition,
    manifests: Mapping[str, NodeManifest],
    out: list[PlanStepOut],
    *,
    start_node_id: str | None,
    ran_definition: FlowDefinition | None,
    recorded: Mapping[str, RecordedStep],
    mocked: set[str],
) -> None:
    """resume-plan R5: fill each row's options, changes, recorded cost and
    default (D1, D7). Before the start point a recorded, unchanged step reuses;
    a changed step that is cheap and pure runs; a changed step that is expensive
    or sends has no default and needs a choice. From the start on, a sending
    step previews if it can, else stops before; the start itself sends."""
    nodes = {node.id: node for node in definition.nodes}
    triggers = {
        node.id
        for node in definition.nodes
        if (manifest := manifests.get(node.type)) is not None and manifest.kind == "trigger"
    }
    if start_node_id is not None:
        after_start, _ = partial_run_nodes(definition, manifests, start_node_id)
        after_start.discard(start_node_id)
    else:  # a whole-flow run starts at the trigger
        after_start = set(nodes) - triggers
    ran_nodes = {node.id: node for node in ran_definition.nodes} if ran_definition else {}
    changed = {
        node_id
        for node_id, node in nodes.items()
        if ran_definition is not None and field_changes(ran_nodes.get(node_id), node)
    }
    feeds: dict[str, set[str]] = {}
    for edge in data_edges(definition, manifests):
        feeds.setdefault(edge.to_node, set()).add(edge.from_node)
    for node_id, node in nodes.items():
        feeds.setdefault(node_id, set()).update(
            ref for ref in node_refs(node.params) if ref in nodes and ref != node_id
        )
    runs = {step.node_id for step in out if step.how == "run"}
    for step in out:
        node_id = step.node_id
        node = nodes[node_id]
        manifest = manifests.get(node.type)
        sends = step.side_effecting
        can_preview = bool(manifest is not None and manifest.supports_dry_run)
        record = recorded.get(node_id)
        if ran_definition is not None:
            step.changed = field_changes(ran_nodes.get(node_id), node)
        step.input_changed = sorted(
            source for source in feeds.get(node_id, ()) if source in changed or source in runs
        )
        if record is not None:
            step.recorded_cost = record.cost
            step.recorded_dry_run = record.dry_run
        is_start = node_id == start_node_id or (start_node_id is None and node_id in triggers)
        before_start = not is_start and node_id not in after_start
        step.options = [
            PlanOptionOut(
                source="reuse",
                available=record is not None and not is_start,
                reason=None
                if record is not None and not is_start
                else "The step being run can't reuse its own output"
                if is_start
                else "No run picked in Data from"
                if not recorded
                else "That run recorded no output for this step",
            ),
            PlanOptionOut(
                source="case",
                available=node_id in mocked,
                reason=None if node_id in mocked else "The test case has no data for this step",
            ),
            PlanOptionOut(
                source="run",
                available=not sends,
                reason="This step sends: choose Send or Preview only" if sends else None,
            ),
            PlanOptionOut(
                source="send",
                available=sends,
                reason=None if sends else "This step sends nothing",
            ),
            PlanOptionOut(
                source="preview",
                available=sends and can_preview,
                reason=None
                if sends and can_preview
                else "This step sends nothing"
                if not sends
                else "This step can't build a request without sending it",
            ),
            PlanOptionOut(
                source="stop",
                available=node_id in after_start,
                reason=None
                if node_id in after_start
                else "Only steps after the start can be stopped before",
            ),
        ]
        cost = record.cost if record is not None else None
        expensive = cost is not None and (
            cost.cost_usd > 0
            or cost.tokens_in + cost.tokens_out > 0
            or cost.duration_ms >= EXPENSIVE_MS
        )
        stale = node_id in changed or bool(step.input_changed)
        default: PlanSource | None
        if is_start:
            default = ("preview" if can_preview else "send") if sends else "run"
        elif not before_start:
            default = ("preview" if can_preview else "stop") if sends else "run"
        elif node_id in mocked:
            default = "case"
        elif record is not None and not stale:
            default = "reuse"
        elif sends or (record is not None and expensive):
            default = None  # D1: the author picks
        else:
            default = "run"
        step.default = default
        step.needs_choice = default is None


async def recorded_steps(
    store: Any, workspace_id: str, source_run_id: str, node_ids: Collection[str]
) -> set[str]:
    """The steps a past run recorded an output for. Probes the same keys the
    engine reads (`step_output_key`), so a step the store has expired is not
    claimed as recorded here and then missing at run time."""
    found: set[str] = set()
    for node_id in node_ids:
        doc = await store.get_json(step_output_key(workspace_id, source_run_id, node_id))
        if isinstance(doc, dict) and any(isinstance(v, list) for v in doc.values()):
            found.add(node_id)
    return found


async def recorded_facts(conn: AsyncConnection, source_run_id: str) -> dict[str, RecordedStep]:
    """resume-plan R5: what each step of the source run cost and whether it was
    a dry run, from its succeeded rows (every attempt and iteration summed). A
    top-level step only: a nested step's row carries its path, not its id."""
    rows = (
        await conn.execute(
            text(
                "SELECT node_id, COALESCE(SUM(duration_ms), 0) AS duration_ms,"
                " COALESCE(SUM(tokens_in), 0) AS tokens_in,"
                " COALESCE(SUM(tokens_out), 0) AS tokens_out,"
                " COALESCE(SUM(cost_usd), 0) AS cost_usd,"
                " COALESCE(BOOL_OR((sent ->> 'dry_run')::boolean), false) AS dry_run"
                " FROM run_steps WHERE run_id = :id AND status = 'succeeded'"
                " GROUP BY node_id"
            ),
            {"id": source_run_id},
        )
    ).all()
    return {
        str(row.node_id): RecordedStep(
            cost=PlanCostOut(
                duration_ms=int(row.duration_ms),
                tokens_in=int(row.tokens_in),
                tokens_out=int(row.tokens_out),
                cost_usd=float(row.cost_usd),
            ),
            dry_run=bool(row.dry_run),
        )
        for row in rows
    }


async def _source_run(conn: AsyncConnection, flow_id: str, run_id: str) -> None:
    row = (
        await conn.execute(
            text("SELECT flow_id FROM runs WHERE id = :id"),
            {"id": run_id},
        )
    ).first()
    if row is None:
        raise RunPlanError(404, "not_found", f"run {run_id} not found")
    if str(row.flow_id) != flow_id:
        raise RunPlanError(422, "validation_error", f"run {run_id} is a run of another workflow")


async def _variables_before(
    conn: AsyncConnection,
    run_id: str,
    definition: FlowDefinition,
    recorded: Collection[str],
) -> dict[str, Any]:
    """`$vars` as a past run had them at the end of the last recorded step this
    run will not re-run: the state the scoped steps would have started from.
    Order is the flow's execution order, so "last" means "nearest the start"."""
    if not recorded:
        return {}
    rows = (
        await conn.execute(
            text(
                "SELECT node_id, variables FROM run_steps"
                " WHERE run_id = :id AND status = 'succeeded' AND variables IS NOT NULL"
            ),
            {"id": run_id},
        )
    ).all()
    snapshots = {str(row.node_id): row.variables for row in rows if row.node_id in recorded}
    for node_id in reversed(definition.nodes_in_order):
        snapshot = snapshots.get(node_id)
        if isinstance(snapshot, dict):
            return dict(snapshot)
    return {}


async def resolve_run_options(
    conn: AsyncConnection,
    store: Any,
    definition: FlowDefinition,
    manifests: Mapping[str, NodeManifest],
    *,
    flow_id: str,
    workspace_id: str,
    start_node_id: str | None,
    scope: Literal["flow", "step", "from"] | None,
    source_run_id: str | None = None,
    mocks: Mapping[str, StepMock] | None = None,
    variables: Mapping[str, Any] | None = None,
    live: Collection[str] = (),
    dry_run: bool = False,
    overrides: Mapping[str, Mapping[str, Any]] | None = None,
    rerun: Collection[str] = (),
    stop_before: Collection[str] = (),
) -> tuple[RunOptions, ScopedPlan]:
    """The `RunOptions` an editor run writes, and the plan it will run.

    With a `source_run_id` (Test with a past run), every step that run
    recorded stands in for itself unless the scope runs it, and `$vars` starts
    from that run's snapshot. Explicit `variables` win over the snapshot."""
    if start_node_id is not None and all(node.id != start_node_id for node in definition.nodes):
        raise RunPlanError(
            422, "validation_error", f"step {start_node_id!r} is not in this workflow"
        )
    if scope in ("step", "from") and start_node_id is None:
        raise RunPlanError(422, "validation_error", f"scope {scope!r} needs a start_node_id")
    known = {node.id for node in definition.nodes}
    for field, named in (("rerun", rerun), ("stop_before", stop_before)):
        unknown = sorted(set(named) - known)
        if unknown:
            raise RunPlanError(
                422, "validation_error", f"{field} names steps not in this workflow: {unknown}"
            )
    options = RunOptions(
        start_node_id=start_node_id,
        scope=scope,
        source_run_id=source_run_id,
        mocks=dict(mocks or {}),
        live=list(live),
        dry_run=dry_run,
        overrides={step: dict(params) for step, params in (overrides or {}).items()},
        rerun=sorted(set(rerun)),
        stop_before=sorted(set(stop_before)),
    )
    recorded: set[str] = set()
    snapshot: dict[str, Any] = {}
    if source_run_id is not None and options.resolved_scope != "flow":
        await _source_run(conn, flow_id, source_run_id)
        recorded = await recorded_steps(
            store,
            workspace_id,
            source_run_id,
            [node.id for node in definition.nodes if node.id != start_node_id],
        )
    # Planned against the params the run will execute: a case's overrides can
    # add or drop a `$node()` reference, and the planner follows those.
    plan = scoped_plan(
        apply_step_overrides(definition, options.overrides),
        manifests,
        scope=options.resolved_scope,
        start_node_id=start_node_id,
        mocked=options.mocks,
        recorded=recorded,
        rerun=options.rerun,
        stop_before=options.stop_before,
    )
    if recorded:
        used = {node_id for node_id, how in plan.sources.items() if how == "recorded"}
        snapshot = await _variables_before(conn, source_run_id or "", definition, used)
    options.variables = {**snapshot, **dict(variables or {})}
    return options, plan
