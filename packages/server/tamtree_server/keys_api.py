"""P9.3 API-key management (SEC-A5, §7.1): `/api/keys` — mint, list, and
revoke the Bearer keys that authenticate the `/v1` surface.

The plaintext token is returned exactly once, in the create response; the
row stores only the SHA-256 `key_hash` plus the indexed `prefix`. Revocation
is a soft flip (`revoked_at`) so the row survives for the audit trail —
there is no hard DELETE. Both mutations write SEC-H1 `audit_log` rows in the
same transaction. Route minimums (admin) live in the P9.3 authz matrix.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_kernel.ids import uuid7

from tamtree_server.audit import record_audit
from tamtree_server.auth import WorkspaceDep, generate_api_key, require_workspace
from tamtree_server.v1 import V1_SCOPES, ApiError, DepsDep, V1Deps

__all__ = ["keys_router"]

keys_router = APIRouter(prefix="/api", dependencies=[Depends(require_workspace)])

# A fresh key gets every capability scope; `admin` (the superset) is opt-in.
DEFAULT_KEY_SCOPES = ["run:flow", "read:runs", "write:flows"]


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    """One transaction carrying the session workspace's RLS context."""
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield conn


# -- schemas ------------------------------------------------------------------


class KeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    scopes: list[str] = Field(default_factory=lambda: list(DEFAULT_KEY_SCOPES))
    # P9.7 per-key limits, enforced at the /v1 gate. None = unlimited.
    rate_limit_rpm: int | None = Field(default=None, ge=1)
    daily_quota: int | None = Field(default=None, ge=1)
    max_concurrency: int | None = Field(default=None, ge=1)


class KeyOut(BaseModel):
    id: str
    name: str
    prefix: str
    scopes: list[str]
    rate_limit_rpm: int | None = None
    daily_quota: int | None = None
    max_concurrency: int | None = None
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None


class KeyCreated(KeyOut):
    key: str  # the plaintext token — shown exactly once (SEC-A5)


class KeyList(BaseModel):
    items: list[KeyOut]


# -- routes -------------------------------------------------------------------


@keys_router.get("/keys")
async def list_keys(deps: DepsDep, ctx: WorkspaceDep) -> KeyList:
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT id, name, prefix, scopes, rate_limit_rpm, daily_quota,"
                    " max_concurrency, created_at, last_used_at, revoked_at"
                    " FROM api_keys ORDER BY created_at DESC"
                )
            )
        ).all()
    return KeyList(
        items=[
            KeyOut(
                id=str(row.id),
                name=row.name,
                prefix=row.prefix,
                scopes=list(row.scopes),
                rate_limit_rpm=row.rate_limit_rpm,
                daily_quota=row.daily_quota,
                max_concurrency=row.max_concurrency,
                created_at=row.created_at,
                last_used_at=row.last_used_at,
                revoked_at=row.revoked_at,
            )
            for row in rows
        ]
    )


@keys_router.post("/keys", status_code=201)
async def create_key(body: KeyCreate, deps: DepsDep, ctx: WorkspaceDep) -> KeyCreated:
    invalid = [s for s in body.scopes if s not in V1_SCOPES]
    if invalid or not body.scopes:
        raise ApiError(
            422,
            "validation_error",
            f"scopes must be a non-empty subset of {list(V1_SCOPES)}",
            detail={"invalid": invalid},
        )
    token, prefix, key_hash = generate_api_key(ctx.workspace_id)
    key_id = str(uuid7())
    async with _tx(deps, ctx.workspace_id) as conn:
        created = (
            await conn.execute(
                text(
                    "INSERT INTO api_keys (id, workspace_id, name, key_hash, prefix, scopes,"
                    " rate_limit_rpm, daily_quota, max_concurrency)"
                    " VALUES (:id, :ws, :name, :key_hash, :prefix, :scopes,"
                    " :rate_limit_rpm, :daily_quota, :max_concurrency)"
                    " RETURNING created_at"
                ),
                {
                    "id": key_id,
                    "ws": ctx.workspace_id,
                    "name": body.name,
                    "key_hash": key_hash,
                    "prefix": prefix,
                    "scopes": body.scopes,
                    "rate_limit_rpm": body.rate_limit_rpm,
                    "daily_quota": body.daily_quota,
                    "max_concurrency": body.max_concurrency,
                },
            )
        ).one()
        await record_audit(
            conn,
            ctx,
            action="api_key.create",
            target_type="api_key",
            target_id=key_id,
            metadata={"name": body.name, "prefix": prefix, "scopes": body.scopes},
        )
    return KeyCreated(
        id=key_id,
        name=body.name,
        prefix=prefix,
        scopes=body.scopes,
        rate_limit_rpm=body.rate_limit_rpm,
        daily_quota=body.daily_quota,
        max_concurrency=body.max_concurrency,
        created_at=created.created_at,
        last_used_at=None,
        revoked_at=None,
        key=token,
    )


@keys_router.delete("/keys/{key_id}", status_code=204)
async def revoke_key(key_id: str, deps: DepsDep, ctx: WorkspaceDep) -> Response:
    """Revoke (soft): the key stops verifying immediately; the row stays for
    the audit trail. Idempotent — revoking a revoked key is a no-op 204."""
    async with _tx(deps, ctx.workspace_id) as conn:
        row = (
            await conn.execute(
                text(
                    "UPDATE api_keys SET revoked_at = now()"
                    " WHERE id = :id AND revoked_at IS NULL RETURNING prefix"
                ),
                {"id": key_id},
            )
        ).first()
        if row is None:
            already = (
                await conn.execute(text("SELECT 1 FROM api_keys WHERE id = :id"), {"id": key_id})
            ).first()
            if already is None:
                raise ApiError(404, "not_found", f"API key {key_id} not found")
            return Response(status_code=204)  # already revoked — no second audit row
        await record_audit(
            conn,
            ctx,
            action="api_key.revoke",
            target_type="api_key",
            target_id=key_id,
            metadata={"prefix": row.prefix},
        )
    return Response(status_code=204)
