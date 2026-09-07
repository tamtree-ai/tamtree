"""T8 acceptance: the money columns hold a real price, an unpriced call is
representable as such, and a budget can warn before it cuts off.

Each of these is a bug that was invisible in the schema:

- `numeric(12,6)` silently rounded a sub-micro-dollar call to $0 on write, so
  no amount of correct pricing upstream could have survived the column.
- `cost_usd NOT NULL DEFAULT 0` had no way to say "we could not price this",
  which is how 464,710 real OpenRouter tokens came to sit in the ledger at
  $0.000000 for two months.
- `budgets` could only hard-stop.
"""

import uuid
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

pytestmark = pytest.mark.asyncio

MONEY_COLUMNS = (
    ("usage_ledger", "cost_usd"),
    ("run_steps", "cost_usd"),
    ("runs", "total_cost_usd"),
)


async def _seed_workspace(admin_engine: AsyncEngine) -> str:
    ws_id = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :slug, :slug)"),
            {"id": ws_id, "slug": f"ws-{ws_id[:8]}"},
        )
    return ws_id


@pytest.mark.parametrize(("table", "column"), MONEY_COLUMNS)
async def test_money_columns_hold_ten_decimals(
    admin_engine: AsyncEngine, table: str, column: str
) -> None:
    """Eight integer digits for $99,999,999; ten decimals for one cheap
    embedding. Six decimals bottomed out at a micro-dollar."""
    async with admin_engine.begin() as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT numeric_precision, numeric_scale FROM information_schema.columns"
                    " WHERE table_name = :t AND column_name = :c"
                ),
                {"t": table, "c": column},
            )
        ).first()
    assert row is not None
    assert (row.numeric_precision, row.numeric_scale) == (18, 10)


@pytest.mark.parametrize("table", ["usage_ledger", "run_steps"])
async def test_a_cost_can_be_unknown(admin_engine: AsyncEngine, table: str) -> None:
    """Nullable, and with no default — a caller that says nothing about cost
    now means "unknown". `DEFAULT 0` would have kept writing the very zero this
    migration exists to stop."""
    async with admin_engine.begin() as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT is_nullable, column_default FROM information_schema.columns"
                    " WHERE table_name = :t AND column_name = 'cost_usd'"
                ),
                {"t": table},
            )
        ).first()
    assert row is not None
    assert row.is_nullable == "YES"
    assert row.column_default is None


@pytest.mark.parametrize("table", ["usage_ledger", "run_steps"])
async def test_cost_source_accepts_every_rung_and_nothing_else(
    admin_engine: AsyncEngine, table: str
) -> None:
    """The CHECK is the schema's copy of `resolve_cost`'s ladder. A typo'd
    source would otherwise reach the UI as an unrenderable label.

    Scoped by `conrelid`: both tables are partitioned, and every partition
    carries its own copy of the parent's constraint under the same name."""
    async with admin_engine.begin() as conn:
        clause = (
            await conn.execute(
                text(
                    "SELECT pg_get_constraintdef(oid) AS def FROM pg_constraint"
                    " WHERE conname = :name AND conrelid = CAST(:table AS regclass)"
                ),
                {"name": f"{table}_cost_source_check", "table": table},
            )
        ).scalar_one()
    for source in ("billed", "listed", "free", "catalog", "unpriced"):
        assert f"'{source}'" in clause
    assert "IS NULL" in clause  # a pre-T8 row makes no claim about its source


async def test_a_sub_micro_dollar_call_survives_the_round_trip(
    admin_engine: AsyncEngine,
) -> None:
    """The regression in one row: at numeric(12,6) this stored as 0.000000."""
    ws_id = await _seed_workspace(admin_engine)
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO usage_ledger (workspace_id, node_id, tokens_in, tokens_out,"
                " cost_usd, cost_source) VALUES (:ws, 'embed:1', 1, 0, :cost, 'listed')"
            ),
            {"ws": ws_id, "cost": Decimal("0.0000001500")},
        )
        stored = (
            await conn.execute(
                text("SELECT cost_usd FROM usage_ledger WHERE workspace_id = :ws"),
                {"ws": ws_id},
            )
        ).scalar_one()
    assert stored == Decimal("0.0000001500")


async def test_an_unpriced_row_sums_to_nothing_and_can_still_be_counted(
    admin_engine: AsyncEngine,
) -> None:
    """Why NULL rather than 0: both contribute nothing to a total, but only NULL
    can be told apart from a genuinely free call afterwards."""
    ws_id = await _seed_workspace(admin_engine)
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO usage_ledger (workspace_id, node_id, tokens_in, tokens_out,"
                " cost_usd, cost_source) VALUES"
                " (:ws, 'a', 100, 10, 0.5, 'billed'),"
                " (:ws, 'b', 200, 20, NULL, 'unpriced'),"
                " (:ws, 'c', 300, 30, 0, 'free')"
            ),
            {"ws": ws_id},
        )
        row = (
            await conn.execute(
                text(
                    "SELECT COALESCE(SUM(cost_usd), 0) AS total,"
                    " COUNT(*) FILTER (WHERE cost_source = 'unpriced') AS unpriced,"
                    " COUNT(*) FILTER (WHERE cost_source = 'free') AS free"
                    " FROM usage_ledger WHERE workspace_id = :ws"
                ),
                {"ws": ws_id},
            )
        ).first()
    assert row is not None
    assert row.total == Decimal("0.5")
    assert (row.unpriced, row.free) == (1, 1)


async def test_a_bad_cost_source_is_rejected(admin_engine: AsyncEngine) -> None:
    ws_id = await _seed_workspace(admin_engine)
    with pytest.raises((IntegrityError, DBAPIError)):
        async with admin_engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO usage_ledger (workspace_id, node_id, tokens_in, cost_source)"
                    " VALUES (:ws, 'x', 1, 'guessed')"
                ),
                {"ws": ws_id},
            )


async def test_budgets_warn_before_they_cut_off(admin_engine: AsyncEngine) -> None:
    """A cap that only ever hard-stops is a bad product (decision 2). The
    threshold is a percentage of the limit so it cannot drift out of range when
    the limit moves; an existing budget row gets 80."""
    ws_id = await _seed_workspace(admin_engine)
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO budgets (workspace_id, monthly_limit_usd) VALUES (:ws, 100)"),
            {"ws": ws_id},
        )
        pct = (
            await conn.execute(
                text("SELECT warn_threshold_pct FROM budgets WHERE workspace_id = :ws"),
                {"ws": ws_id},
            )
        ).scalar_one()
    assert pct == 80


@pytest.mark.parametrize("pct", [0, 101])
async def test_a_warn_threshold_outside_the_range_is_rejected(
    admin_engine: AsyncEngine, pct: int
) -> None:
    ws_id = await _seed_workspace(admin_engine)
    with pytest.raises((IntegrityError, DBAPIError)):
        async with admin_engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO budgets (workspace_id, monthly_limit_usd, warn_threshold_pct)"
                    " VALUES (:ws, 100, :pct)"
                ),
                {"ws": ws_id, "pct": pct},
            )
