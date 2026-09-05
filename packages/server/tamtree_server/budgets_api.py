"""P4.9 budgets & usage studio surface (§10): `/api/budgets` — the single
per-workspace monthly-limit row consumed by the kill-switch check — and
`/api/usage/summary`, a month-to-date rollup over `usage_ledger`.

Layering (§20.2): this module reads/writes only `budgets` and `usage_ledger`
via plain SQL — it never imports `tamtree_ai`, so it stays outside the
guarded try/except block in `app.py` that other AI-dependent routers use.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.cost_bands import cost_band_columns
from tamtree_server.v1 import ApiError, DepsDep, V1Deps

__all__ = ["budgets_router"]

budgets_router = APIRouter(prefix="/api", dependencies=[Depends(require_workspace)])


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


class BudgetPut(BaseModel):
    monthly_limit_usd: Decimal
    enabled: bool = True


class BudgetOut(BaseModel):
    monthly_limit_usd: Decimal
    enabled: bool
    created_at: datetime
    updated_at: datetime


class BudgetEnvelope(BaseModel):
    budget: BudgetOut | None


class UsageSummaryOut(BaseModel):
    month: str
    tokens_in: int
    tokens_out: int
    #: `cost_exact + cost_estimated` — what the budget meter charges against.
    cost_usd: Decimal
    #: T10: how much of that figure is the provider's own number, how much is a
    #: public rate card, and how many calls no rung of the ladder could price at
    #: all. A budget shown against a total that silently omits unpriced spend is
    #: the original bug wearing a different hat — see `cost_bands`.
    cost_exact: Decimal
    cost_estimated: Decimal
    unpriced_calls: int
    # P14 T9.3: total bytes the workspace holds in the Asset Library — the
    # storage axis the `assets.storage` EntitlementGate meters against (spend
    # lives in `cost_usd`; this is a distinct dimension). All-time, not
    # month-to-date: stored bytes are a standing total, not a monthly flow.
    storage_bytes: int
    budget: BudgetOut | None


_BUDGET_SELECT = (
    "SELECT monthly_limit_usd, enabled, created_at, updated_at"
    " FROM budgets WHERE workspace_id = :ws"
)


def _budget_out(row: Any) -> BudgetOut:
    return BudgetOut(
        monthly_limit_usd=row.monthly_limit_usd,
        enabled=row.enabled,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def _fetch_budget(conn: AsyncConnection, workspace_id: str) -> BudgetOut | None:
    row = (await conn.execute(text(_BUDGET_SELECT), {"ws": workspace_id})).first()
    return None if row is None else _budget_out(row)


def _check_limit(monthly_limit_usd: Decimal) -> None:
    if monthly_limit_usd <= 0:
        raise ApiError(422, "validation_error", "monthly_limit_usd must be greater than 0")


# -- routes ---------------------------------------------------------------


@budgets_router.get("/budgets")
async def get_budget(ctx: WorkspaceDep, deps: DepsDep) -> BudgetEnvelope:
    async with _tx(deps, ctx.workspace_id) as conn:
        budget = await _fetch_budget(conn, ctx.workspace_id)
    return BudgetEnvelope(budget=budget)


@budgets_router.put("/budgets")
async def put_budget(body: BudgetPut, ctx: WorkspaceDep, deps: DepsDep) -> BudgetEnvelope:
    _check_limit(body.monthly_limit_usd)
    async with _tx(deps, ctx.workspace_id) as conn:
        await conn.execute(
            text(
                "INSERT INTO budgets (workspace_id, monthly_limit_usd, enabled)"
                " VALUES (:ws, :limit, :enabled)"
                " ON CONFLICT (workspace_id) DO UPDATE SET"
                " monthly_limit_usd = EXCLUDED.monthly_limit_usd,"
                " enabled = EXCLUDED.enabled,"
                " updated_at = now()"
            ),
            {"ws": ctx.workspace_id, "limit": body.monthly_limit_usd, "enabled": body.enabled},
        )
        budget = await _fetch_budget(conn, ctx.workspace_id)
    if budget is None:
        raise ApiError(500, "internal", "budget upsert failed")
    return BudgetEnvelope(budget=budget)


@budgets_router.delete("/budgets", status_code=204)
async def delete_budget(ctx: WorkspaceDep, deps: DepsDep) -> Response:
    async with _tx(deps, ctx.workspace_id) as conn:
        await conn.execute(
            text("DELETE FROM budgets WHERE workspace_id = :ws"), {"ws": ctx.workspace_id}
        )
    return Response(status_code=204)


@budgets_router.get("/usage/summary")
async def usage_summary(ctx: WorkspaceDep, deps: DepsDep) -> UsageSummaryOut:
    async with _tx(deps, ctx.workspace_id) as conn:
        totals = (
            await conn.execute(
                text(
                    "SELECT COALESCE(SUM(tokens_in), 0) AS tokens_in,"
                    " COALESCE(SUM(tokens_out), 0) AS tokens_out,"
                    f" {cost_band_columns()}"
                    " FROM usage_ledger"
                    " WHERE workspace_id = :ws"
                    " AND created_at >= date_trunc('month', now())"
                ),
                {"ws": ctx.workspace_id},
            )
        ).one()
        month = (
            await conn.execute(text("SELECT to_char(date_trunc('month', now()), 'YYYY-MM') AS m"))
        ).scalar_one()
        storage_bytes = (
            await conn.execute(
                text(
                    "SELECT COALESCE(SUM(size_bytes), 0) AS b FROM assets WHERE workspace_id = :ws"
                ),
                {"ws": ctx.workspace_id},
            )
        ).scalar_one()
        budget = await _fetch_budget(conn, ctx.workspace_id)
    return UsageSummaryOut(
        month=str(month),
        tokens_in=int(totals.tokens_in),
        tokens_out=int(totals.tokens_out),
        cost_usd=totals.cost_exact + totals.cost_estimated,
        cost_exact=totals.cost_exact,
        cost_estimated=totals.cost_estimated,
        unpriced_calls=int(totals.unpriced_calls),
        storage_bytes=int(storage_bytes),
        budget=budget,
    )
