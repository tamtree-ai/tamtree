"""P6.6 routing-rules surface (`/api/routing-rules`) — WS3 model routing.

⚠️ **Temporary compatibility shim.** The three tiers are now ordinary rows in
`model_collections` (see the `model_collections` migration), and this module is
a thin translation over them so the shipped `/routing` page keeps working
unchanged while the schema moves underneath it. It is deleted, along with that
page, when `/api/model-collections` and the Model collections pages land — see
`changes/2026-08-19-model-collections/03-implementation-plan.md`, phase C.

Nothing new should be built against this surface, and the tier enum below stays
deliberately closed: a collection the user creates is not addressable here, only
the three legacy slugs are. The point of the shim is that
`tests/test_routing_rules_api.py` passes **unmodified** — that is what proves
the translation is faithful.

The wire contract is unchanged: a per-tier ordered list of model-profile *names*.
Underneath, membership is by profile id with a dense `position`, so a write is a
delete-and-reinsert of the whole ordered list in one transaction — which is what
the array assignment already was.

Profile names are validated against the workspace's `model_profiles` at write
time (422 on an unknown name) so a rule can only reference models the workspace
has; the resolver still skips members that later disappear and falls back to the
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

# Only used when a tier is written for a workspace whose collection row does not
# exist yet — a workspace created after the backfill, or one that never had a
# rule. Mirrors the migration's copy so the two agree on what a tier reads like.
_TIER_NAMES = {"fast": "Fast", "balanced": "Balanced", "deep": "Deep"}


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


# One row per tier that has at least one member, with its members inlined in
# `position` order. A tier collection with no members is omitted, matching the
# old behaviour where an emptied rule was deleted rather than stored empty.
_SELECT = (
    "SELECT c.slug AS tier, c.updated_at,"
    " array_remove(array_agg(p.name ORDER BY m.position), NULL) AS profile_names"
    " FROM model_collections c"
    " LEFT JOIN model_collection_members m ON m.collection_id = c.id"
    " LEFT JOIN model_profiles p ON p.id = m.profile_id"
    " WHERE c.slug = ANY(CAST(:tiers AS text[])) AND c.builtin IS NULL"
    " GROUP BY c.slug, c.updated_at"
    " HAVING count(m.profile_id) > 0"
)


def _rule_out(row: object) -> RoutingRuleOut:
    r = row
    return RoutingRuleOut(
        tier=str(r.tier),  # type: ignore[attr-defined]
        profile_names=list(r.profile_names or []),  # type: ignore[attr-defined]
        updated_at=r.updated_at,  # type: ignore[attr-defined]
    )


@routing_rules_router.get("")
async def list_routing_rules(ctx: WorkspaceDep, deps: DepsDep) -> RoutingRulePage:
    """The workspace's routing rules, one per configured tier."""
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            await conn.execute(text(f"{_SELECT} ORDER BY c.slug"), {"tiers": list(_TIERS)})
        ).all()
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
        profile_ids: list[str] = []
        if names:
            # Resolve names → ids in one pass, and use the same lookup to spot
            # the unknown ones, so a name that vanished between the two is not
            # silently dropped from the write.
            found = {
                str(row.name): str(row.id)
                for row in (
                    await conn.execute(
                        text(
                            "SELECT id, name FROM model_profiles"
                            " WHERE name = ANY(CAST(:names AS text[]))"
                        ),
                        {"names": names},
                    )
                ).all()
            }
            missing = [name for name in names if name not in found]
            if missing:
                raise ApiError(
                    422, "unknown_profile", f"no such model profile(s): {', '.join(missing)}"
                )
            # dict.fromkeys keeps first-seen order while collapsing a repeat —
            # the membership PK is (collection_id, profile_id), so one profile
            # cannot occupy two positions. Names are deduped in the same pass so
            # the echoed list matches what was actually stored.
            names = list(dict.fromkeys(names))
            profile_ids = [found[name] for name in names]

        collection_id = (
            await conn.execute(
                text(
                    "INSERT INTO model_collections (workspace_id, slug, name, modality)"
                    " VALUES (NULLIF(current_setting('app.workspace_id', true), '')::uuid,"
                    " :slug, :name, 'chat')"
                    " ON CONFLICT (workspace_id, slug)"
                    " DO UPDATE SET updated_at = now()"
                    " RETURNING id"
                ),
                {"slug": tier, "name": _TIER_NAMES[tier]},
            )
        ).scalar_one()

        await conn.execute(
            text("DELETE FROM model_collection_members WHERE collection_id = :cid"),
            {"cid": collection_id},
        )
        for position, profile_id in enumerate(profile_ids):
            await conn.execute(
                text(
                    "INSERT INTO model_collection_members"
                    " (collection_id, profile_id, workspace_id, position)"
                    " VALUES (:cid, :pid,"
                    " NULLIF(current_setting('app.workspace_id', true), '')::uuid, :pos)"
                ),
                {"cid": collection_id, "pid": profile_id, "pos": position},
            )

        row = (
            await conn.execute(
                text("SELECT slug AS tier, updated_at FROM model_collections WHERE id = :cid"),
                {"cid": collection_id},
            )
        ).first()
    assert row is not None
    return RoutingRuleOut(tier=str(row.tier), profile_names=names, updated_at=row.updated_at)


@routing_rules_router.delete("/{tier}", status_code=204, response_class=Response)
async def delete_routing_rule(tier: str, ctx: WorkspaceDep, deps: DepsDep) -> Response:
    """Clear a tier. The collection row itself survives — it is an ordinary
    collection now, and deleting the row would drop a name the user may have
    renamed. Emptying it restores the pre-rule behaviour (fall back to the
    pinned model or the workspace default), which is what the old DELETE did."""
    async with _tx(deps, ctx.workspace_id) as conn:
        result = await conn.execute(
            text(
                "DELETE FROM model_collection_members m"
                " USING model_collections c"
                " WHERE m.collection_id = c.id AND c.slug = :slug AND c.builtin IS NULL"
                " RETURNING c.slug"
            ),
            {"slug": tier},
        )
        if result.first() is None:
            raise ApiError(404, "not_found", f"no routing rule for tier {tier}")
        await conn.execute(
            text("UPDATE model_collections SET updated_at = now() WHERE slug = :slug"),
            {"slug": tier},
        )
    return Response(status_code=204)
