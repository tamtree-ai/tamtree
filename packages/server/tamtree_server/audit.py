"""P7.2 governance audit writer (§13) — one append-only `audit_log` row
(migration 0024) per mandatory-affecting control-plane mutation, denied
attempts included.

The caller passes its own workspace-scoped connection: a `success` row
commits atomically with the mutation it records; a `denied` row is written
in its own short transaction *before* the 403/409 raises, so the row
survives the aborted request. Append-only means no update/delete surface
here — just the INSERT.
"""

import json
import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_kernel.hooks import WorkspaceContext

__all__ = ["record_audit"]

_INSERT = text(
    "INSERT INTO audit_log"
    " (workspace_id, actor_user_id, actor_role, action, target_type, target_id,"
    "  outcome, metadata)"
    " VALUES (:workspace_id, :actor_user_id, :actor_role, :action, :target_type,"
    "  :target_id, :outcome, CAST(:metadata AS jsonb))"
)


def _actor_user_id(principal: str) -> str | None:
    """`"user:{uuid}"` → the uuid; api-key/visitor principals → None."""
    kind, _, raw = principal.partition(":")
    if kind != "user":
        return None
    try:
        return str(uuid.UUID(raw))
    except ValueError:
        return None


async def record_audit(
    conn: AsyncConnection,
    ctx: WorkspaceContext,
    *,
    action: str,
    target_type: str,
    target_id: str | None = None,
    outcome: str = "success",
    metadata: dict[str, Any] | None = None,
) -> None:
    """Write one audit row inside the caller's transaction.

    `action` is a dotted verb (`policy.downgrade`, `guardrail.disable`);
    `outcome` is `success | denied` (the table CHECK rejects anything else).
    """
    # TODO(P9.x): also fan out to registry.audit_sink() (external-sink seam,
    # tamtree_kernel.hooks.AuditSink) once the SIEM forwarder lands.
    actor_user_id = _actor_user_id(ctx.principal)
    payload = dict(metadata or {})
    if actor_user_id is None and ctx.principal:
        # Non-user actors (api keys, webhooks, system) have no users row —
        # keep the principal itself so the row stays attributable (SEC-H1).
        payload.setdefault("principal", ctx.principal)
    await conn.execute(
        _INSERT,
        {
            "workspace_id": ctx.workspace_id,
            "actor_user_id": actor_user_id,
            "actor_role": ctx.role,
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "outcome": outcome,
            "metadata": json.dumps(payload),
        },
    )
