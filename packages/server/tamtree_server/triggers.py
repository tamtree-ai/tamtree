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
import math
from datetime import timedelta

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_engine import (
    TQ_DEFAULT,
    TQ_IO,
    PollFireInput,
    PollFireWorkflow,
    ScheduleFireInput,
    ScheduleFireWorkflow,
)
from tamtree_sdk import FlowDefinition, NodeInstance
from tamtree_sdk.ids import uuid7
from temporalio.client import (
    Client as TemporalClient,
)
from temporalio.client import (
    Schedule,
    ScheduleActionStartWorkflow,
    ScheduleIntervalSpec,
    ScheduleOverlapPolicy,
    SchedulePolicy,
    ScheduleSpec,
)
from temporalio.service import RPCError

from tamtree_server.settings import Settings
from tamtree_server.v1 import ApiError

__all__ = ["deregister_flow_triggers", "register_flow_triggers"]

# NodeInstance.type -> triggers.type enum value. Only mapped node types
# register.
TRIGGER_NODE_KINDS: dict[str, str] = {
    "tamtree.webhook_trigger": "webhook",
    "tamtree.schedule_trigger": "schedule",
    "tamtree.poll_trigger": "polling",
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
    polls: list[tuple[str, NodeInstance]] = []  # trigger row id -> node
    settings: Settings | None = None  # built once per registration, only if needed
    for node in definition.nodes:
        kind = TRIGGER_NODE_KINDS.get(node.type)
        if kind is None:
            continue
        if kind == "polling":
            # Validate (incl. the I1 per-workspace cap) *before* the INSERT so
            # the count reflects only already-registered polling triggers.
            settings = settings or Settings()
            await _require_poll(conn, workspace_id=workspace_id, node=node, settings=settings)
        trigger_id = str(uuid7())
        # Persist the node's credential *references* (type -> credential_id, never
        # secrets — I7) so the worker resolves auth from `triggers.config` without
        # reloading the flow definition. Only kinds that bind credentials (polling)
        # carry the key.
        config_payload = {"node_id": node.id, **node.params}
        if node.credentials:
            config_payload["credentials"] = node.credentials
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
                "config": json.dumps(config_payload),
            },
        )
        if kind == "webhook":
            await _register_webhook_path(
                conn, workspace_id=workspace_id, flow_id=flow_id, node=node
            )
        elif kind == "schedule":
            _require_cron(node)
            schedules.append((trigger_id, node))
        elif kind == "polling":
            # Seed the durable cursor/dedupe/health row in the same transaction
            # as the trigger row (defaults fill the rest); it dies with the
            # trigger via ON DELETE CASCADE.
            await conn.execute(
                text("INSERT INTO trigger_state (trigger_id, workspace_id) VALUES (:tid, :ws)"),
                {"tid": trigger_id, "ws": workspace_id},
            )
            polls.append((trigger_id, node))

    # Temporal Schedules last: every DB-level validation has already passed.
    for trigger_id, node in polls:
        if temporal is None:
            raise ApiError(500, "internal", "temporal is unavailable")
        schedule_id = f"tamtree-trigger-{trigger_id}"
        await temporal.create_schedule(
            schedule_id,
            Schedule(
                action=ScheduleActionStartWorkflow(
                    PollFireWorkflow.run,
                    PollFireInput(
                        trigger_id=trigger_id, flow_id=flow_id, workspace_id=workspace_id
                    ),
                    id=f"fire-{trigger_id}",
                    # I1 fairness: poll fires run on tq-io, never tq-default —
                    # one tenant's chatty polls must not starve pipeline work.
                    task_queue=TQ_IO,
                ),
                spec=ScheduleSpec(
                    intervals=[
                        ScheduleIntervalSpec(every=_poll_interval(node)),
                    ]
                ),
                # A slow poll never stampedes: skip a fire while the prior one runs.
                policy=SchedulePolicy(overlap=ScheduleOverlapPolicy.SKIP),
            ),
        )
        await conn.execute(
            text("UPDATE triggers SET temporal_schedule_id = :sid WHERE id = :id"),
            {"sid": schedule_id, "id": trigger_id},
        )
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


def _poll_interval_minutes(node: NodeInstance) -> float:
    """The validated `interval_minutes` param as a number (default 5).
    Rejects NaN/inf too — NaN slips past any `<` floor comparison and both
    blow up `timedelta` after the trigger rows are already written (a 500
    mid-activation instead of a 422)."""
    raw = node.params.get("interval_minutes", 5)
    try:
        value = float(raw)
    except (TypeError, ValueError):
        value = math.nan
    if not math.isfinite(value):
        raise ApiError(
            422,
            "validation_error",
            f"poll trigger {node.id!r} 'interval_minutes' must be a finite number",
        )
    return value


def _poll_interval(node: NodeInstance) -> timedelta:
    return timedelta(minutes=_poll_interval_minutes(node))


async def _require_poll(
    conn: AsyncConnection, *, workspace_id: str, node: NodeInstance, settings: Settings
) -> None:
    """TR1 activation validation (I1 caps): a non-empty address, an interval at
    or above the instance floor, and the workspace under its polling-trigger
    cap. Runs before the trigger INSERT so the cap count excludes this row."""
    url = node.params.get("url")
    if not isinstance(url, str) or not url.strip():
        raise ApiError(
            422,
            "validation_error",
            f"poll trigger {node.id!r} has no 'url' — set the address to check before activating",
        )
    if _poll_interval_minutes(node) < settings.min_poll_interval_minutes:
        raise ApiError(
            422,
            "validation_error",
            f"poll trigger {node.id!r} checks too often — the minimum is every "
            f"{settings.min_poll_interval_minutes} minute(s)",
        )
    # Serialize concurrent activations of the same workspace for the rest of
    # this transaction, closing the count→INSERT race that could overshoot the
    # cap (an advisory xact lock needs no table grants and releases on commit).
    await conn.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended('poll-cap:' || :ws, 0))"),
        {"ws": workspace_id},
    )
    count = (
        await conn.execute(
            text("SELECT count(*) FROM triggers WHERE workspace_id = :ws AND type = 'polling'"),
            {"ws": workspace_id},
        )
    ).scalar_one()
    if int(count) >= settings.max_polling_triggers_per_workspace:
        raise ApiError(
            422,
            "validation_error",
            "this workspace already has the maximum "
            f"{settings.max_polling_triggers_per_workspace} polling triggers",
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
