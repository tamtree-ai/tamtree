"""P4.7 policies CRUD (`/api/policies`) — versioned governance markdown (D12).

P7.2 governance: any change that creates, edits, deletes, or downgrades a
**mandatory** policy is owner/admin-only, and every such attempt — allowed or
denied — writes an `audit_log` row (§13). Advisory-only changes keep the
original any-editor behavior, unaudited.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Literal, Protocol

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_sdk.hooks import WorkspaceContext
from tamtree_sdk.ids import uuid7

from tamtree_server.audit import record_audit
from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.v1 import ApiError, DepsDep, V1Deps

__all__ = ["policies_router"]

policies_router = APIRouter(prefix="/api/policies", dependencies=[Depends(require_workspace)])

PolicyEnforcement = Literal["advisory", "mandatory"]

# §7.1 roles that may touch a mandatory policy (P7.2 governance).
_ADMIN_ROLES = {"owner", "admin"}


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield conn


async def _rescan_workspace_skills(deps: V1Deps, workspace_id: str) -> None:
    """P7.8: a policy change re-scans every non-quarantined skill version in the
    workspace (a policy edit can change what a scan should reject). Best-effort —
    a boot without the tamtree-system client is a no-op; an already-quarantined
    version stays quarantined and is skipped."""
    if deps.temporal_system is None:
        return
    from tamtree_engine import TQ_DEFAULT, SkillScanInput
    from tamtree_engine.workflows import SkillScanWorkflow

    async with _tx(deps, workspace_id) as conn:
        rows = (
            await conn.execute(
                text("SELECT id FROM skill_versions WHERE scan_status <> 'quarantined'")
            )
        ).all()
    for row in rows:
        version_id = str(row.id)
        await deps.temporal_system.start_workflow(
            SkillScanWorkflow.run,
            SkillScanInput(workspace_id=workspace_id, skill_version_id=version_id),
            id=f"skill-scan-{version_id}-{uuid7()}",
            task_queue=TQ_DEFAULT,
        )


async def _deny_mandatory_change(
    deps: V1Deps,
    ctx: WorkspaceContext,
    *,
    action: str,
    target_id: str | None,
    metadata: dict[str, Any],
) -> None:
    """Audit the denied attempt in its own short transaction, then 403.

    Callers may hold an open transaction of their own; this one uses a second
    pooled connection so the denied row commits even though the caller's
    transaction rolls back when the 403 raises.
    """
    async with _tx(deps, ctx.workspace_id) as conn:
        await record_audit(
            conn,
            ctx,
            action=action,
            target_type="policy",
            target_id=target_id,
            outcome="denied",
            metadata=metadata,
        )
    raise ApiError(403, "forbidden", "Only an owner or admin can change a mandatory policy")


class PolicyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    content_md: str = ""
    enforcement: PolicyEnforcement = "advisory"


class PolicyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    content_md: str | None = None
    enforcement: PolicyEnforcement | None = None


class PolicyOut(BaseModel):
    id: str
    name: str
    content_md: str
    enforcement: PolicyEnforcement
    version: int
    created_at: datetime
    updated_at: datetime


class PolicyPage(BaseModel):
    items: list[PolicyOut]


class PolicyVersionOut(BaseModel):
    """One row of a policy's history. `content_md` is carried only by the
    single-version read — a history list is a table of contents, and policy
    bodies are unbounded markdown."""

    id: str
    version: int
    created_at: datetime
    is_active: bool
    content_md: str | None = None


class PolicyVersionPage(BaseModel):
    items: list[PolicyVersionOut]


class PolicyRow(Protocol):
    id: object
    name: str
    content_md: str
    enforcement: str
    version: int
    created_at: datetime
    updated_at: datetime


def _policy_out(row: PolicyRow) -> PolicyOut:
    enforcement: PolicyEnforcement = "mandatory" if row.enforcement == "mandatory" else "advisory"
    return PolicyOut(
        id=str(row.id),
        name=str(row.name),
        content_md=str(row.content_md or ""),
        enforcement=enforcement,
        version=int(row.version),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@policies_router.get("")
async def list_policies(ctx: WorkspaceDep, deps: DepsDep) -> PolicyPage:
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT p.id, p.name, p.enforcement, p.updated_at, p.created_at,"
                    " COALESCE(v.content_md, '') AS content_md,"
                    " COALESCE(v.version, 0) AS version"
                    " FROM policies p"
                    " LEFT JOIN policy_versions v ON v.id = p.active_version_id"
                    " ORDER BY p.name"
                )
            )
        ).all()
    return PolicyPage(items=[_policy_out(row) for row in rows])


@policies_router.post("", status_code=201)
async def create_policy(body: PolicyCreate, ctx: WorkspaceDep, deps: DepsDep) -> PolicyOut:
    if body.enforcement == "mandatory" and ctx.role not in _ADMIN_ROLES:
        await _deny_mandatory_change(
            deps,
            ctx,
            action="policy.create",
            target_id=None,
            metadata={"name": body.name, "enforcement": "mandatory"},
        )
    policy_id = str(uuid7())
    version_id = str(uuid7())
    async with _tx(deps, ctx.workspace_id) as conn:
        await conn.execute(
            text(
                "INSERT INTO policies (id, workspace_id, name, enforcement)"
                " VALUES (:id, :workspace_id, :name, :enforcement)"
            ),
            {
                "id": policy_id,
                "workspace_id": ctx.workspace_id,
                "name": body.name,
                "enforcement": body.enforcement,
            },
        )
        await conn.execute(
            text(
                "INSERT INTO policy_versions"
                " (id, workspace_id, policy_id, version, content_md)"
                " VALUES (:id, :workspace_id, :policy_id, 1, :content_md)"
            ),
            {
                "id": version_id,
                "workspace_id": ctx.workspace_id,
                "policy_id": policy_id,
                "content_md": body.content_md,
            },
        )
        await conn.execute(
            text(
                "UPDATE policies SET active_version_id = :version_id, updated_at = now()"
                " WHERE id = :id"
            ),
            {"version_id": version_id, "id": policy_id},
        )
        if body.enforcement == "mandatory":
            await record_audit(
                conn,
                ctx,
                action="policy.create",
                target_type="policy",
                target_id=policy_id,
                metadata={"name": body.name, "enforcement": "mandatory"},
            )
        row = (
            await conn.execute(
                text(
                    "SELECT p.id, p.name, p.enforcement, p.created_at, p.updated_at,"
                    " v.content_md, v.version"
                    " FROM policies p"
                    " JOIN policy_versions v ON v.id = p.active_version_id"
                    " WHERE p.id = :id"
                ),
                {"id": policy_id},
            )
        ).first()
    if row is None:
        raise ApiError(500, "internal", "policy create failed")
    await _rescan_workspace_skills(deps, ctx.workspace_id)
    return _policy_out(row)


@policies_router.patch("/{policy_id}")
async def update_policy(
    policy_id: str, body: PolicyUpdate, ctx: WorkspaceDep, deps: DepsDep
) -> PolicyOut:
    async with _tx(deps, ctx.workspace_id) as conn:
        current = (
            await conn.execute(
                text("SELECT id, name, enforcement FROM policies WHERE id = :id"),
                {"id": policy_id},
            )
        ).first()
        if current is None:
            raise ApiError(404, "not_found", f"policy {policy_id} not found")
        # P7.2: any update touching a mandatory policy (currently mandatory,
        # or the patch promotes to mandatory) is owner/admin-only + audited.
        was_mandatory = current.enforcement == "mandatory"
        touches_mandatory = was_mandatory or body.enforcement == "mandatory"
        downgrades = was_mandatory and body.enforcement == "advisory"
        action = "policy.downgrade" if downgrades else "policy.update"
        audit_metadata = {
            "name": body.name or str(current.name),
            "old_enforcement": str(current.enforcement),
            "new_enforcement": body.enforcement or str(current.enforcement),
        }
        if touches_mandatory and ctx.role not in _ADMIN_ROLES:
            # The denied row commits in its own transaction (this one rolls
            # back empty when the 403 raises).
            await _deny_mandatory_change(
                deps, ctx, action=action, target_id=policy_id, metadata=audit_metadata
            )
        if body.name is not None or body.enforcement is not None:
            await conn.execute(
                text(
                    "UPDATE policies SET"
                    " name = COALESCE(:name, name),"
                    " enforcement = COALESCE(:enforcement, enforcement),"
                    " updated_at = now()"
                    " WHERE id = :id"
                ),
                {
                    "name": body.name,
                    "enforcement": body.enforcement,
                    "id": policy_id,
                },
            )
        if body.content_md is not None:
            next_version = (
                await conn.execute(
                    text(
                        "SELECT COALESCE(MAX(version), 0) + 1 AS v"
                        " FROM policy_versions WHERE policy_id = :id"
                    ),
                    {"id": policy_id},
                )
            ).scalar_one()
            version_id = str(uuid7())
            await conn.execute(
                text(
                    "INSERT INTO policy_versions"
                    " (id, workspace_id, policy_id, version, content_md)"
                    " VALUES (:id, :workspace_id, :policy_id, :version, :content_md)"
                ),
                {
                    "id": version_id,
                    "workspace_id": ctx.workspace_id,
                    "policy_id": policy_id,
                    "version": next_version,
                    "content_md": body.content_md,
                },
            )
            await conn.execute(
                text(
                    "UPDATE policies SET active_version_id = :version_id, updated_at = now()"
                    " WHERE id = :id"
                ),
                {"version_id": version_id, "id": policy_id},
            )
        if touches_mandatory:
            await record_audit(
                conn,
                ctx,
                action=action,
                target_type="policy",
                target_id=policy_id,
                metadata=audit_metadata,
            )
        row = (
            await conn.execute(
                text(
                    "SELECT p.id, p.name, p.enforcement, p.created_at, p.updated_at,"
                    " v.content_md, v.version"
                    " FROM policies p"
                    " LEFT JOIN policy_versions v ON v.id = p.active_version_id"
                    " WHERE p.id = :id"
                ),
                {"id": policy_id},
            )
        ).first()
    if row is None:
        raise ApiError(404, "not_found", f"policy {policy_id} not found")
    await _rescan_workspace_skills(deps, ctx.workspace_id)
    return _policy_out(row)


@policies_router.delete("/{policy_id}", status_code=204, response_class=Response)
async def delete_policy(policy_id: str, ctx: WorkspaceDep, deps: DepsDep) -> Response:
    async with _tx(deps, ctx.workspace_id) as conn:
        current = (
            await conn.execute(
                text("SELECT name, enforcement FROM policies WHERE id = :id"),
                {"id": policy_id},
            )
        ).first()
        if current is None:
            raise ApiError(404, "not_found", f"policy {policy_id} not found")
        is_mandatory = current.enforcement == "mandatory"
        if is_mandatory and ctx.role not in _ADMIN_ROLES:
            await _deny_mandatory_change(
                deps,
                ctx,
                action="policy.delete",
                target_id=policy_id,
                metadata={"name": str(current.name), "enforcement": "mandatory"},
            )
        await conn.execute(text("DELETE FROM policies WHERE id = :id"), {"id": policy_id})
        if is_mandatory:
            await record_audit(
                conn,
                ctx,
                action="policy.delete",
                target_type="policy",
                target_id=policy_id,
                metadata={"name": str(current.name), "enforcement": "mandatory"},
            )
    await _rescan_workspace_skills(deps, ctx.workspace_id)
    return Response(status_code=204)


async def _require_policy(conn: AsyncConnection, policy_id: str) -> None:
    """404 for both "no such policy" and "not this workspace's" — RLS turns
    the latter into a no-row, so they are indistinguishable by design."""
    exists = (
        await conn.execute(text("SELECT 1 FROM policies WHERE id = :id"), {"id": policy_id})
    ).first()
    if exists is None:
        raise ApiError(404, "not_found", f"policy {policy_id} not found")


@policies_router.get("/{policy_id}/versions")
async def list_policy_versions(
    policy_id: str, ctx: WorkspaceDep, deps: DepsDep
) -> PolicyVersionPage:
    """The policy's history, newest first. Versions are append-only: an edit
    writes a new row, it never rewrites an old one."""
    async with _tx(deps, ctx.workspace_id) as conn:
        await _require_policy(conn, policy_id)
        rows = (
            await conn.execute(
                text(
                    "SELECT v.id, v.version, v.created_at,"
                    " (v.id = p.active_version_id) AS is_active"
                    " FROM policy_versions v JOIN policies p ON p.id = v.policy_id"
                    " WHERE v.policy_id = :policy_id"
                    " ORDER BY v.version DESC"
                ),
                {"policy_id": policy_id},
            )
        ).all()
    return PolicyVersionPage(
        items=[
            PolicyVersionOut(
                id=str(row.id),
                version=int(row.version),
                created_at=row.created_at,
                is_active=bool(row.is_active),
            )
            for row in rows
        ]
    )


@policies_router.get("/{policy_id}/versions/{version}")
async def get_policy_version(
    policy_id: str, version: int, ctx: WorkspaceDep, deps: DepsDep
) -> PolicyVersionOut:
    """One historical version, with its content — what "Restore" reads."""
    async with _tx(deps, ctx.workspace_id) as conn:
        await _require_policy(conn, policy_id)
        row = (
            await conn.execute(
                text(
                    "SELECT v.id, v.version, v.created_at, v.content_md,"
                    " (v.id = p.active_version_id) AS is_active"
                    " FROM policy_versions v JOIN policies p ON p.id = v.policy_id"
                    " WHERE v.policy_id = :policy_id AND v.version = :version"
                ),
                {"policy_id": policy_id, "version": version},
            )
        ).first()
    if row is None:
        raise ApiError(404, "not_found", f"policy {policy_id} has no version {version}")
    return PolicyVersionOut(
        id=str(row.id),
        version=int(row.version),
        created_at=row.created_at,
        is_active=bool(row.is_active),
        content_md=str(row.content_md or ""),
    )
