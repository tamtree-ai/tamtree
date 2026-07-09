"""P6.6 routing-rules surface (`/api/routing-rules`) — WS3 model routing.

A workspace-scoped, RLS-confined CRUD over `routing_rules`: the per-tier
ordered list of model-profile names an agent/node routes through (a cascade).
Tiers are a fixed enum (`fast | balanced | deep`) — at most one rule per tier
(`UNIQUE(workspace_id, tier)`), so the write is an upsert keyed by tier.

Profile names are validated against the workspace's `model_profiles` at write
time (422 on an unknown name) so a rule can only reference models the workspace
has; the resolver still skips names that later disappear and falls back to the
workspace default, so a rule never hard-fails a run.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.v1 import ApiError, DepsDep, V1Deps

__all__ = ["routing_rules_router"]

routing_rules_router = APIRouter(
    prefix="/api/routing-rules", dependencies=[Depends(require_workspace)]
)

_TIERS = ("fast", "balanced", "deep")


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield conn


class RoutingRuleOut(BaseModel):
    tier: str
    profile_names: list[str]
    updated_at: datetime


class RoutingRulePage(BaseModel):
    items: list[RoutingRuleOut]


class RoutingRuleUpsert(BaseModel):
    profile_names: list[str]


def _rule_out(row: object) -> RoutingRuleOut:
    r = row
    return RoutingRuleOut(
        tier=str(r.tier),  # type: ignore[attr-defined]
        profile_names=list(r.profile_names or []),  # type: ignore[attr-defined]
        updated_at=r.updated_at,  # type: ignore[attr-defined]
    )


_SELECT = "SELECT tier, profile_names, updated_at FROM routing_rules"


@routing_rules_router.get("")
async def list_routing_rules(ctx: WorkspaceDep, deps: DepsDep) -> RoutingRulePage:
    """The workspace's routing rules, one per configured tier."""
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (await conn.execute(text(f"{_SELECT} ORDER BY tier"))).all()
    return RoutingRulePage(items=[_rule_out(row) for row in rows])


@routing_rules_router.put("/{tier}")
async def upsert_routing_rule(
    tier: str, body: RoutingRuleUpsert, ctx: WorkspaceDep, deps: DepsDep
) -> RoutingRuleOut:
    """Set the ordered profile list for a tier (create or replace). Rejects an
    unknown tier or any profile name the workspace does not have."""
    if tier not in _TIERS:
        raise ApiError(422, "invalid_tier", f"tier must be one of {', '.join(_TIERS)}")
    names = [name for name in body.profile_names if name]
    async with _tx(deps, ctx.workspace_id) as conn:
        if names:
            existing = {
                str(row.name)
                for row in (
                    await conn.execute(
                        text(
                            "SELECT name FROM model_profiles"
                            " WHERE name = ANY(CAST(:names AS text[]))"
                        ),
                        {"names": names},
                    )
                ).all()
            }
            missing = [name for name in names if name not in existing]
            if missing:
                raise ApiError(
                    422, "unknown_profile", f"no such model profile(s): {', '.join(missing)}"
                )
        row = (
            await conn.execute(
                text(
                    "INSERT INTO routing_rules (workspace_id, tier, profile_names)"
                    " VALUES (NULLIF(current_setting('app.workspace_id', true), '')::uuid,"
                    " :tier, :names)"
                    " ON CONFLICT (workspace_id, tier)"
                    " DO UPDATE SET profile_names = EXCLUDED.profile_names, updated_at = now()"
                    " RETURNING tier, profile_names, updated_at"
                ),
                {"tier": tier, "names": names},
            )
        ).first()
    assert row is not None
    return _rule_out(row)


@routing_rules_router.delete("/{tier}", status_code=204, response_class=Response)
async def delete_routing_rule(tier: str, ctx: WorkspaceDep, deps: DepsDep) -> Response:
    async with _tx(deps, ctx.workspace_id) as conn:
        result = await conn.execute(
            text("DELETE FROM routing_rules WHERE tier = :tier RETURNING tier"), {"tier": tier}
        )
        if result.first() is None:
            raise ApiError(404, "not_found", f"no routing rule for tier {tier}")
    return Response(status_code=204)
