"""P3.1/P3.2 trigger registration (WS1 activation lifecycle): activation
converges the `triggers` table (and its per-kind registrations) to the
trigger nodes in the flow's *published* definition; deactivation removes
them.

The seam is the node-type → `trigger_kind` map: webhook triggers also get a
`webhooks` path-registry row (the public `POST /webhook/{path}` routes on
it, P3.2); P3.3 adds the schedule trigger (plus its Temporal Schedule tied
to `triggers.temporal_schedule_id`). Manual triggers are never registered —
they fire from the editor/API, not from activation.
"""

import json

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_sdk import FlowDefinition, NodeInstance
from tamtree_sdk.ids import uuid7

from tamtree_server.v1 import ApiError

__all__ = ["deregister_flow_triggers", "register_flow_triggers"]

# NodeInstance.type -> triggers.type enum value. Only mapped node types
# register; P3.3 (schedule) extends this map.
TRIGGER_NODE_KINDS: dict[str, str] = {"tamtree.webhook_trigger": "webhook"}


async def register_flow_triggers(
    conn: AsyncConnection,
    *,
    workspace_id: str,
    flow_id: str,
    definition: FlowDefinition,
) -> None:
    """Converge registrations to the published definition (delete + recreate,
    idempotent — safe on re-activate and on republish while active)."""
    await deregister_flow_triggers(conn, workspace_id=workspace_id, flow_id=flow_id)
    for node in definition.nodes:
        kind = TRIGGER_NODE_KINDS.get(node.type)
        if kind is None:
            continue
        await conn.execute(
            text(
                "INSERT INTO triggers (id, workspace_id, flow_id, type, config)"
                " VALUES (:id, :ws, :flow_id, :type, CAST(:config AS jsonb))"
            ),
            {
                "id": str(uuid7()),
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
    conn: AsyncConnection, *, workspace_id: str, flow_id: str
) -> None:
    await conn.execute(
        text("DELETE FROM triggers WHERE flow_id = :flow_id AND workspace_id = :ws"),
        {"flow_id": flow_id, "ws": workspace_id},
    )
    await conn.execute(
        text("DELETE FROM webhooks WHERE flow_id = :flow_id AND workspace_id = :ws"),
        {"flow_id": flow_id, "ws": workspace_id},
    )
