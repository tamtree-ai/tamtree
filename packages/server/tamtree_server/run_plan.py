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
    scoped_plan,
    side_effect_mode,
    step_output_key,
)
from tamtree_engine.step_overrides import apply_step_overrides
from tamtree_kernel import FlowDefinition
from tamtree_plugin_sdk import NodeManifest

__all__ = [
    "PlanStepOut",
    "RunPlanError",
    "plan_steps",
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
    return out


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
    options = RunOptions(
        start_node_id=start_node_id,
        scope=scope,
        source_run_id=source_run_id,
        mocks=dict(mocks or {}),
        live=list(live),
        dry_run=dry_run,
        overrides={step: dict(params) for step, params in (overrides or {}).items()},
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
    )
    if recorded:
        used = {node_id for node_id, how in plan.sources.items() if how == "recorded"}
        snapshot = await _variables_before(conn, source_run_id or "", definition, used)
    options.variables = {**snapshot, **dict(variables or {})}
    return options, plan
