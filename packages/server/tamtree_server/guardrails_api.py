"""P7.1 guardrails surface (`/api/guardrails`) — WS4 workspace rule config.

Detectors are ON by default (the runner enrolls every registered detector);
a `guardrails` row is an *override* — disable one, change its applied
action / error policy / tier, or set per-detector config. The list endpoint
returns the effective view: every registered detector with its override (or
defaults) so the UI can render the full table. The judge model for async
detectors is the `guardrail_model_profile` workspace setting, managed here
too (`GET/PUT /api/guardrails/judge-profile`).
"""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_sdk import PluginRegistry
from tamtree_sdk.guardrails import detector_tier

from tamtree_server.audit import record_audit
from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.v1 import ApiError, DepsDep, V1Deps

__all__ = ["guardrails_router"]

guardrails_router = APIRouter(prefix="/api/guardrails", dependencies=[Depends(require_workspace)])

_ACTIONS = (
    "allow",
    "redact",
    "block",
    "regenerate",
    "escalate_to_human",
    "flag",
    "retract_and_regenerate",
)
_JUDGE_SETTING = "guardrail_model_profile"


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield conn


def _registry(request: Request) -> PluginRegistry:
    registry = getattr(request.app.state, "registry", None)
    if isinstance(registry, PluginRegistry):
        return registry
    registry = PluginRegistry()
    registry.discover()
    request.app.state.registry = registry
    return registry


class GuardrailRuleOut(BaseModel):
    detector: str
    tier: str  # effective tier (override or the detector's declared tier)
    passes: list[str]
    enabled: bool = True
    action: str | None = None
    fail_closed: bool = False
    tier_override: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    overridden: bool = False  # a guardrails row exists for this detector


class GuardrailRulePage(BaseModel):
    items: list[GuardrailRuleOut]


class GuardrailRuleUpsert(BaseModel):
    enabled: bool = True
    action: str | None = None
    fail_closed: bool = False
    tier_override: Literal["inline", "async"] | None = None
    config: dict[str, Any] = Field(default_factory=dict)


class JudgeProfileOut(BaseModel):
    profile_name: str | None


_SELECT = "SELECT detector, enabled, action, fail_closed, tier_override, config FROM guardrails"


def _row_config(row: Any) -> dict[str, Any]:
    config = row.config
    if isinstance(config, str):
        config = json.loads(config)
    return config if isinstance(config, dict) else {}


@guardrails_router.get("")
async def list_guardrails(request: Request, ctx: WorkspaceDep, deps: DepsDep) -> GuardrailRulePage:
    """Every registered detector with its workspace override (or defaults)."""
    detectors = _registry(request).guardrails()
    async with _tx(deps, ctx.workspace_id) as conn:
        overrides = {str(row.detector): row for row in (await conn.execute(text(_SELECT))).all()}
    items: list[GuardrailRuleOut] = []
    for name in sorted(detectors):
        detector = detectors[name]
        row = overrides.get(name)
        tier_override = str(row.tier_override) if row is not None and row.tier_override else None
        items.append(
            GuardrailRuleOut(
                detector=name,
                tier=tier_override or detector_tier(detector),
                passes=sorted(detector.passes),
                enabled=bool(row.enabled) if row is not None else True,
                action=str(row.action) if row is not None and row.action else None,
                fail_closed=bool(row.fail_closed) if row is not None else False,
                tier_override=tier_override,
                config=_row_config(row) if row is not None else {},
                overridden=row is not None,
            )
        )
    # Orphan overrides (their detector's plugin was removed) still show, so
    # they can be deleted from the UI.
    for name, row in sorted(overrides.items()):
        if name in detectors:
            continue
        items.append(
            GuardrailRuleOut(
                detector=name,
                tier=str(row.tier_override) if row.tier_override else "inline",
                passes=[],
                enabled=bool(row.enabled),
                action=str(row.action) if row.action else None,
                fail_closed=bool(row.fail_closed),
                tier_override=str(row.tier_override) if row.tier_override else None,
                config=_row_config(row),
                overridden=True,
            )
        )
    return GuardrailRulePage(items=items)


# Declared before the parameterized /{detector} routes so "judge-profile"
# never matches the path parameter.
@guardrails_router.get("/judge-profile")
async def get_judge_profile(ctx: WorkspaceDep, deps: DepsDep) -> JudgeProfileOut:
    async with _tx(deps, ctx.workspace_id) as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT settings->>:key AS profile_name FROM workspaces"
                    " WHERE id = NULLIF(current_setting('app.workspace_id', true), '')::uuid"
                ),
                {"key": _JUDGE_SETTING},
            )
        ).first()
    return JudgeProfileOut(profile_name=row.profile_name if row is not None else None)


@guardrails_router.put("/judge-profile")
async def put_judge_profile(
    body: JudgeProfileOut, ctx: WorkspaceDep, deps: DepsDep
) -> JudgeProfileOut:
    """Set (or clear, with null) the workspace's guardrail judge profile."""
    async with _tx(deps, ctx.workspace_id) as conn:
        if body.profile_name:
            exists = (
                await conn.execute(
                    text("SELECT 1 FROM model_profiles WHERE name = :name"),
                    {"name": body.profile_name},
                )
            ).first()
            if exists is None:
                raise ApiError(
                    422, "unknown_profile", f"no such model profile: {body.profile_name}"
                )
            await conn.execute(
                text(
                    "UPDATE workspaces SET settings = jsonb_set(settings, :path,"
                    " to_jsonb(CAST(:value AS text)), true), updated_at = now()"
                    " WHERE id = NULLIF(current_setting('app.workspace_id', true), '')::uuid"
                ),
                # asyncpg binds the text[] path parameter from a Python list —
                # a "{key}" literal string raises DataError at execute time.
                {"path": [_JUDGE_SETTING], "value": body.profile_name},
            )
        else:
            await conn.execute(
                text(
                    "UPDATE workspaces SET settings = settings - :key, updated_at = now()"
                    " WHERE id = NULLIF(current_setting('app.workspace_id', true), '')::uuid"
                ),
                {"key": _JUDGE_SETTING},
            )
    return JudgeProfileOut(profile_name=body.profile_name or None)


@guardrails_router.put("/{detector}")
async def upsert_guardrail(
    detector: str, body: GuardrailRuleUpsert, request: Request, ctx: WorkspaceDep, deps: DepsDep
) -> GuardrailRuleOut:
    """Create or replace the workspace override for one detector."""
    detectors = _registry(request).guardrails()
    if detector not in detectors:
        raise ApiError(422, "unknown_detector", f"no registered guardrail detector {detector!r}")
    if body.action is not None and body.action not in _ACTIONS:
        raise ApiError(422, "invalid_action", f"action must be one of {', '.join(_ACTIONS)}")
    # P7.2 carve-out: `policy_compliance` cannot be disabled (any role) while
    # the workspace has a mandatory policy — the escape hatch is downgrading
    # the policy to advisory first. The denied attempt is audited (§13).
    if detector == "policy_compliance" and not body.enabled:
        has_mandatory = False
        async with _tx(deps, ctx.workspace_id) as conn:
            has_mandatory = bool(
                (
                    await conn.execute(
                        text(
                            "SELECT EXISTS (SELECT 1 FROM policies WHERE enforcement = 'mandatory')"
                        )
                    )
                ).scalar_one()
            )
            if has_mandatory:
                await record_audit(
                    conn,
                    ctx,
                    action="guardrail.disable",
                    target_type="guardrail",
                    target_id="policy_compliance",
                    outcome="denied",
                    metadata={"reason": "mandatory_policy_exists"},
                )
        if has_mandatory:
            raise ApiError(
                409,
                "conflict",
                "policy_compliance can't be turned off while a mandatory policy exists —"
                " downgrade the policy to advisory first",
            )
    async with _tx(deps, ctx.workspace_id) as conn:
        row = (
            await conn.execute(
                text(
                    "INSERT INTO guardrails"
                    " (workspace_id, detector, enabled, action, fail_closed, tier_override,"
                    "  config)"
                    " VALUES (NULLIF(current_setting('app.workspace_id', true), '')::uuid,"
                    "  :detector, :enabled, :action, :fail_closed, :tier_override,"
                    "  CAST(:config AS jsonb))"
                    " ON CONFLICT (workspace_id, detector) DO UPDATE SET"
                    "  enabled = EXCLUDED.enabled, action = EXCLUDED.action,"
                    "  fail_closed = EXCLUDED.fail_closed,"
                    "  tier_override = EXCLUDED.tier_override,"
                    "  config = EXCLUDED.config, updated_at = now()"
                    " RETURNING detector, enabled, action, fail_closed, tier_override, config"
                ),
                {
                    "detector": detector,
                    "enabled": body.enabled,
                    "action": body.action,
                    "fail_closed": body.fail_closed,
                    "tier_override": body.tier_override,
                    "config": json.dumps(body.config),
                },
            )
        ).first()
    assert row is not None
    impl = detectors[detector]
    tier_override = str(row.tier_override) if row.tier_override else None
    return GuardrailRuleOut(
        detector=detector,
        tier=tier_override or detector_tier(impl),
        passes=sorted(impl.passes),
        enabled=bool(row.enabled),
        action=str(row.action) if row.action else None,
        fail_closed=bool(row.fail_closed),
        tier_override=tier_override,
        config=_row_config(row),
        overridden=True,
    )


@guardrails_router.delete("/{detector}", status_code=204, response_class=Response)
async def delete_guardrail(detector: str, ctx: WorkspaceDep, deps: DepsDep) -> Response:
    """Drop the override — the detector reverts to its defaults (still on)."""
    async with _tx(deps, ctx.workspace_id) as conn:
        result = await conn.execute(
            text("DELETE FROM guardrails WHERE detector = :detector RETURNING detector"),
            {"detector": detector},
        )
        if result.first() is None:
            raise ApiError(404, "not_found", f"no guardrail override for {detector!r}")
    return Response(status_code=204)
