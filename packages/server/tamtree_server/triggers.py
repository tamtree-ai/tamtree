"""P3.1 trigger registration (WS1 activation lifecycle): activation converges
the `triggers` table (and its per-kind registrations) to the trigger nodes in
the flow's *published* definition; deactivation removes them.

The seam is the node-type → `trigger_kind` map: P3.2 adds the webhook trigger
(plus its `webhooks` path-registry row), P3.3 the schedule trigger (plus its
Temporal Schedule tied to `triggers.temporal_schedule_id`). Manual triggers
are never registered — they fire from the editor/API, not from activation.
"""

import json

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_sdk import FlowDefinition
from tamtree_sdk.ids import uuid7

__all__ = ["deregister_flow_triggers", "register_flow_triggers"]

# NodeInstance.type -> triggers.type enum value. Only mapped node types
# register; P3.2 (webhook) and P3.3 (schedule) extend this map.
TRIGGER_NODE_KINDS: dict[str, str] = {}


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


async def deregister_flow_triggers(
    conn: AsyncConnection, *, workspace_id: str, flow_id: str
) -> None:
    await conn.execute(
        text("DELETE FROM triggers WHERE flow_id = :flow_id AND workspace_id = :ws"),
        {"flow_id": flow_id, "ws": workspace_id},
    )
