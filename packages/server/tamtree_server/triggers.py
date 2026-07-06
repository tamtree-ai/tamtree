"""P3.1/P3.2/P3.3 trigger registration (WS1 activation lifecycle): activation
converges the `triggers` table (and its per-kind registrations) to the
trigger nodes in the flow's *published* definition; deactivation removes
them.

The seam is the node-type → `trigger_kind` map. Webhook triggers also get a
`webhooks` path-registry row (the public `POST /webhook/{path}` routes on
it, P3.2); schedule triggers get a Temporal Schedule (overlap policy: skip)
whose id lands on `triggers.temporal_schedule_id` (P3.3). Manual triggers
are never registered — they fire from the editor/API, not from activation.

Ordering: validation errors (missing path/cron, taken path) surface from
the DB pass *before* any Temporal Schedule is created, so a rolled-back
transaction leaves no orphan Schedules; a fire from a Schedule orphaned by
a later crash is still harmless — `create_triggered_run` skips inactive
flows.
"""

import contextlib
import json

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_engine import TQ_DEFAULT, ScheduleFireInput, ScheduleFireWorkflow
from tamtree_sdk import FlowDefinition, NodeInstance
from tamtree_sdk.ids import uuid7
from temporalio.client import (
    Client as TemporalClient,
)
from temporalio.client import (
    Schedule,
    ScheduleActionStartWorkflow,
    ScheduleOverlapPolicy,
    SchedulePolicy,
    ScheduleSpec,
)
from temporalio.service import RPCError

from tamtree_server.v1 import ApiError

__all__ = ["deregister_flow_triggers", "register_flow_triggers"]

# NodeInstance.type -> triggers.type enum value. Only mapped node types
# register.
TRIGGER_NODE_KINDS: dict[str, str] = {
    "tamtree.webhook_trigger": "webhook",
    "tamtree.schedule_trigger": "schedule",
}


async def register_flow_triggers(
    conn: AsyncConnection,
    *,
    workspace_id: str,
    flow_id: str,
    definition: FlowDefinition,
    temporal: TemporalClient | None = None,
) -> None:
    """Converge registrations to the published definition (delete + recreate,
    idempotent — safe on re-activate and on republish while active)."""
    await deregister_flow_triggers(
        conn, workspace_id=workspace_id, flow_id=flow_id, temporal=temporal
    )
    schedules: list[tuple[str, NodeInstance]] = []  # trigger row id -> node
    for node in definition.nodes:
        kind = TRIGGER_NODE_KINDS.get(node.type)
        if kind is None:
            continue
        trigger_id = str(uuid7())
        await conn.execute(
            text(
                "INSERT INTO triggers (id, workspace_id, flow_id, type, config)"
                " VALUES (:id, :ws, :flow_id, :type, CAST(:config AS jsonb))"
            ),
            {
                "id": trigger_id,
                "ws": workspace_id,
                "flow_id": flow_id,
                "type": kind,
                "config": json.dumps({"node_id": node.id, **node.params}),
            },
        )
        if kind == "webhook":
            await _register_webhook_path(
                conn, workspace_id=workspace_id, flow_id=flow_id, node=node
            )
        elif kind == "schedule":
            _require_cron(node)
            schedules.append((trigger_id, node))

    # Temporal Schedules last: every DB-level validation has already passed.
    for trigger_id, node in schedules:
        if temporal is None:
            raise ApiError(500, "internal", "temporal is unavailable")
        schedule_id = f"tamtree-trigger-{trigger_id}"
        await temporal.create_schedule(
            schedule_id,
            Schedule(
                action=ScheduleActionStartWorkflow(
                    ScheduleFireWorkflow.run,
                    ScheduleFireInput(flow_id=flow_id, workspace_id=workspace_id),
                    id=f"fire-{trigger_id}",
                    task_queue=TQ_DEFAULT,
                ),
                spec=ScheduleSpec(
                    cron_expressions=[str(node.params["cron"]).strip()],
                    time_zone_name=str(node.params.get("timezone") or "UTC"),
                ),
                policy=SchedulePolicy(overlap=ScheduleOverlapPolicy.SKIP),
            ),
        )
        await conn.execute(
            text("UPDATE triggers SET temporal_schedule_id = :sid WHERE id = :id"),
            {"sid": schedule_id, "id": trigger_id},
        )


def _require_cron(node: NodeInstance) -> None:
    cron = node.params.get("cron")
    if not isinstance(cron, str) or not cron.strip():
        raise ApiError(
            422,
            "validation_error",
            f"schedule trigger {node.id!r} has no 'cron' — set one before activating",
        )


async def _register_webhook_path(
    conn: AsyncConnection, *, workspace_id: str, flow_id: str, node: NodeInstance
) -> None:
    path = node.params.get("path")
    if not isinstance(path, str) or not path.strip():
        raise ApiError(
            422,
            "validation_error",
            f"webhook trigger {node.id!r} has no 'path' — set one before activating",
        )
    try:
        async with conn.begin_nested():  # keep the outer tx usable on conflict
            await conn.execute(
                text(
                    "INSERT INTO webhooks (id, workspace_id, flow_id, path)"
                    " VALUES (:id, :ws, :flow_id, :path)"
                ),
                {"id": str(uuid7()), "ws": workspace_id, "flow_id": flow_id, "path": path.strip()},
            )
    except IntegrityError as error:  # webhooks.path is UNIQUE
        raise ApiError(
            409, "conflict", f"webhook path {path.strip()!r} is already in use"
        ) from error


async def deregister_flow_triggers(
    conn: AsyncConnection,
    *,
    workspace_id: str,
    flow_id: str,
    temporal: TemporalClient | None = None,
) -> None:
    """Delete registrations; Temporal Schedules go first (their ids come
    from the rows about to be deleted). A Schedule already gone is fine."""
    rows = (
        await conn.execute(
            text(
                "SELECT temporal_schedule_id FROM triggers"
                " WHERE flow_id = :flow_id AND workspace_id = :ws"
                " AND temporal_schedule_id IS NOT NULL"
            ),
            {"flow_id": flow_id, "ws": workspace_id},
        )
    ).all()
    for row in rows:
        if temporal is None:
            raise ApiError(500, "internal", "temporal is unavailable")
        # Already-deleted is fine (crash between delete and commit).
        with contextlib.suppress(RPCError):
            await temporal.get_schedule_handle(str(row.temporal_schedule_id)).delete()
    await conn.execute(
        text("DELETE FROM triggers WHERE flow_id = :flow_id AND workspace_id = :ws"),
        {"flow_id": flow_id, "ws": workspace_id},
    )
    await conn.execute(
        text("DELETE FROM webhooks WHERE flow_id = :flow_id AND workspace_id = :ws"),
        {"flow_id": flow_id, "ws": workspace_id},
    )
