"""P4.7 policies CRUD (`/api/policies`) — versioned governance markdown (D12)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Literal, Protocol

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_sdk.ids import uuid7

from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.v1 import ApiError, DepsDep, V1Deps

__all__ = ["policies_router"]

policies_router = APIRouter(prefix="/api/policies", dependencies=[Depends(require_workspace)])

PolicyEnforcement = Literal["advisory", "mandatory"]


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield conn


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
    return _policy_out(row)


@policies_router.patch("/{policy_id}")
async def update_policy(
    policy_id: str, body: PolicyUpdate, ctx: WorkspaceDep, deps: DepsDep
) -> PolicyOut:
    async with _tx(deps, ctx.workspace_id) as conn:
        current = (
            await conn.execute(text("SELECT id FROM policies WHERE id = :id"), {"id": policy_id})
        ).first()
        if current is None:
            raise ApiError(404, "not_found", f"policy {policy_id} not found")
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
    return _policy_out(row)


@policies_router.delete("/{policy_id}", status_code=204, response_class=Response)
async def delete_policy(policy_id: str, ctx: WorkspaceDep, deps: DepsDep) -> Response:
    async with _tx(deps, ctx.workspace_id) as conn:
        result = await conn.execute(
            text("DELETE FROM policies WHERE id = :id RETURNING id"), {"id": policy_id}
        )
        if result.first() is None:
            raise ApiError(404, "not_found", f"policy {policy_id} not found")
    return Response(status_code=204)
