"""Step Workbench 2.6: build a workflow test case from a run or an attempt.

`from-run` with a `scope` (and the new `from-attempt`) produce a `FlowFixture`
rather than a conversation `input`:

- **trigger** items come from the run's input (a whole-flow case);
- **mocks** come from each named step's recorded output, on the port it
  actually emitted on. Steps before the scope always become mocks (they are
  the case's data); inside the scope, side-effecting steps are mocked by
  default (`mock: "side_effecting"`), or a named list, or none;
- **variables** come from the snapshot of the last step before the scope.

Step inputs are not stored (`run_steps` keeps outputs), so a step's input is
rebuilt from its upstream outputs: that is exactly what the mocks are.
`suggest_checks` proposes checks the editor confirms before saving; for a
dry-run source, the content check targets the step's Sent record.
"""

from collections.abc import Mapping, Sequence
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_engine import draft_definition_key, partial_run_nodes, step_output_key
from tamtree_engine import trigger_input_key as _trigger_input_key
from tamtree_evals import FixtureMock, FixtureScope, FixtureTrigger, FlowFixture
from tamtree_kernel import FlowDefinition
from tamtree_plugin_sdk import NodeManifest

__all__ = [
    "MockChoice",
    "SeedError",
    "emitted_port",
    "fixture_from_attempt",
    "fixture_from_run",
    "merge_assertions",
    "suggest_checks",
]

MockChoice = Literal["side_effecting", "none"] | list[str]


class SeedError(Exception):
    def __init__(self, status: int, code: str, message: str, detail: list[str] | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.detail = detail


def emitted_port(doc: Mapping[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    """The port a recorded output actually emitted on: `main` when it has
    items, else the first port that does, else `main` with nothing. A mock
    names one port (`02-data-model.md` §2), which is how a case keeps an If's
    branch or a Switch's case."""
    main = doc.get("main")
    if isinstance(main, list) and main:
        return "main", main
    for port, items in doc.items():
        if isinstance(items, list) and items:
            return str(port), items
    return "main", []


async def load_run_definition(
    conn: AsyncConnection, store: Any, workspace_id: str, run_id: str
) -> tuple[Any, FlowDefinition]:
    """The run row and the definition it executed (published version or the
    draft snapshot), for this workspace."""
    run = (
        await conn.execute(
            text("SELECT id, flow_id, flow_version FROM runs WHERE id = :id"), {"id": run_id}
        )
    ).first()
    if run is None:
        raise SeedError(404, "not_found", f"run {run_id} not found")
    if int(run.flow_version) == 0:
        doc = await store.get_json(draft_definition_key(workspace_id, run_id))
        if doc is None:
            raise SeedError(409, "conflict", f"run {run_id} has no definition snapshot")
        return run, FlowDefinition.model_validate(doc)
    row = (
        await conn.execute(
            text("SELECT definition FROM flow_versions WHERE flow_id = :f AND version = :v"),
            {"f": str(run.flow_id), "v": int(run.flow_version)},
        )
    ).first()
    if row is None:
        raise SeedError(409, "conflict", f"run {run_id}'s flow version is no longer stored")
    return run, FlowDefinition.model_validate(row.definition)


def _in_scope(
    definition: FlowDefinition, manifests: Mapping[str, NodeManifest], scope: FixtureScope
) -> set[str]:
    if scope.kind == "flow" or scope.node is None:
        return {node.id for node in definition.nodes}
    if scope.kind == "step":
        return {scope.node}
    included, _ = partial_run_nodes(definition, manifests, scope.node)
    return set(included)


async def fixture_from_run(
    conn: AsyncConnection,
    store: Any,
    *,
    workspace_id: str,
    run_id: str,
    definition: FlowDefinition,
    manifests: Mapping[str, NodeManifest],
    scope: FixtureScope,
    mock: MockChoice,
) -> FlowFixture:
    scoped = _in_scope(definition, manifests, scope)
    nodes = {node.id: node for node in definition.nodes}
    if isinstance(mock, list):
        unknown = sorted(set(mock) - set(nodes))
        if unknown:
            raise SeedError(422, "validation_error", f"unknown steps to mock: {unknown}")
    wanted: list[str] = []
    for node_id in definition.nodes_in_order:
        if node_id not in scoped:
            wanted.append(node_id)  # before the scope: the case's data
            continue
        if node_id == scope.node:
            continue
        manifest = manifests.get(nodes[node_id].type)
        if mock == "side_effecting":
            if manifest is not None and manifest.is_side_effecting(nodes[node_id].params):
                wanted.append(node_id)
        elif isinstance(mock, list) and node_id in mock:
            wanted.append(node_id)
    mocks: dict[str, FixtureMock] = {}
    missing: list[str] = []
    recorded = {
        str(row.node_id)
        for row in (
            await conn.execute(
                text("SELECT node_id FROM run_steps WHERE run_id = :id"), {"id": run_id}
            )
        ).all()
    }
    for node_id in wanted:
        if node_id not in recorded:
            continue  # the step never ran in this run (a branch not taken)
        doc = await store.get_json(step_output_key(workspace_id, run_id, node_id))
        if not isinstance(doc, dict):
            missing.append(node_id)
            continue
        port, items = emitted_port(doc)
        mocks[node_id] = FixtureMock(port=port, items=items)
    if missing:
        raise SeedError(
            422,
            "outputs_expired",
            "some steps' recorded outputs are no longer stored, so the case can't be built",
            detail=[
                f"step {node_id!r} has no stored output in run {run_id}" for node_id in missing
            ],
        )
    trigger: FixtureTrigger | None = None
    if scope.kind == "flow":
        doc = await store.get_json(_trigger_input_key(workspace_id, run_id))
        items = doc.get("main", []) if isinstance(doc, dict) else []
        trigger = FixtureTrigger(items=[i for i in items if isinstance(i, dict)])
    variables: dict[str, Any] = {}
    if scope.kind != "flow":
        from tamtree_server.run_plan import _variables_before

        variables = await _variables_before(conn, run_id, definition, set(mocks))
    return FlowFixture(scope=scope, trigger=trigger, mocks=mocks, variables=variables)


def fixture_from_attempt(
    definition: FlowDefinition,
    *,
    node_id: str,
    inputs: Mapping[str, Sequence[dict[str, Any]]] | None,
    mocks: Mapping[str, FixtureMock] | None,
    variables: Mapping[str, Any] | None = None,
) -> FlowFixture:
    """A `step` case from an ephemeral attempt (D11). The attempt's input
    becomes pinned outputs of the steps it came from: the client may name
    them (`mocks`); otherwise each input port's items go to the step feeding
    that port."""
    if all(node.id != node_id for node in definition.nodes):
        raise SeedError(422, "validation_error", f"step {node_id!r} is not in this workflow")
    built: dict[str, FixtureMock] = dict(mocks or {})
    if not built and inputs:
        for port, items in inputs.items():
            edge = next(
                (c for c in definition.connections if c.to_node == node_id and c.to_port == port),
                None,
            )
            if edge is None:
                raise SeedError(
                    422, "validation_error", f"nothing feeds input {port!r} of {node_id!r}"
                )
            built[edge.from_node] = FixtureMock(port=edge.from_port, items=list(items))
    return FlowFixture(
        scope=FixtureScope(kind="step", node=node_id),
        mocks=built,
        variables=dict(variables or {}),
    )


def suggest_checks(
    node_id: str,
    ports: Mapping[str, Sequence[dict[str, Any]]],
    *,
    status: str = "succeeded",
    sent: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Unsaved checks for the editor to confirm: the step's status, the
    branch it took, how many items, and its first item — or, after a dry run
    whose output only says `status: "dry_run"`, what it would have sent."""
    checks: list[dict[str, Any]] = [{"type": "step_status", "step": node_id, "status": status}]
    if status != "succeeded":
        return checks
    port, items = emitted_port(dict(ports))
    if port != "main":
        checks.append({"type": "branch_taken", "step": node_id, "port": port})
    checks.append({"type": "item_count", "step": node_id, "port": port, "eq": len(items)})
    if sent is not None and sent.get("dry_run"):
        record = {k: v for k, v in sent.items() if k not in ("dry_run", "headers")}
        checks.append({"type": "equals", "step": node_id, "source": "sent", **_equals(record)})
    elif items:
        first = items[0].get("json", items[0]) if isinstance(items[0], dict) else items[0]
        checks.append({"type": "equals", "step": node_id, "port": port, "value": first})
    return checks


def _equals(record: Mapping[str, Any]) -> dict[str, Any]:
    body = record.get("body")
    if body is not None:
        return {"path": "body", "value": body}
    return {"value": dict(record)}


def merge_assertions(
    existing: Sequence[dict[str, Any]], node_id: str, new: Sequence[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Update "<case>" (Q5): the case's expectations for the scoped step are
    replaced; every other check stays."""
    kept = [a for a in existing if a.get("step") != node_id]
    return [*kept, *new]
