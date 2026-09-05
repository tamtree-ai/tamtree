"""Widen the money columns, make a step's cost nullable, record where it came
from, and give budgets a warning tier (T8).

Three problems, one migration, because they are one problem:

**`numeric(12,6)` cannot hold a cheap call.** Six decimals bottom out at one
micro-dollar. A single small embedding, or one call to a mini model, costs less
than that — so it rounded to zero on the way into the column and no amount of
correct pricing upstream would have survived the write. Ten decimals hold it;
eight integer digits still hold $99,999,999.

**`cost_usd NOT NULL DEFAULT 0` cannot say "we could not price this".** That is
the bug this subproject exists to fix: a model with no price row produced a
zero, a genuinely free model produced a zero, and a sum could not tell them
apart. 464,710 real OpenRouter tokens sat in the ledger at $0.000000 for two
months because of it. `NULL` sums to nothing *and can be counted*, which is
what lets a rollup say "$12.40 plus 6 calls we could not price" instead of
quietly under-reporting (T10).

**`cost_source` says which rung of the ladder priced the row** — `billed` (the
provider's own figure), `listed` (the operator's `model_pricing` rate), `free`
(a local or dev provider), `catalog` (litellm's public map), or `unpriced`.
Without it a $0.0134 that came from a public list price is presented exactly
like one the provider actually charged, and the UI cannot show the difference
(T9). `tamtree_sdk.pricing.resolve_cost` is the one place that decides it.

The column is **nullable with no default**, which is a deliberate reading of
`02-fix-plan.md` T8. The plan asked for history to be labelled `'unpriced'`;
that is right for an old row that spent tokens and wrong for one that made no
model call at all, and there are far more of the latter. Asserting `unpriced`
over both would inflate exactly the "N calls could not be priced" number the
label exists to make trustworthy. So NULL means **"this row predates cost
sourcing"**, no backfill runs, and a reader that wants the plan's count derives
it honestly:

    cost_source = 'unpriced'
      OR (cost_source IS NULL AND (tokens_in > 0 OR tokens_out > 0))

T10 narrowed that by one more clause — `AND COALESCE(cost_usd, 0) = 0`, since a
legacy row carrying a real figure was priced by the code of its day — and
`tamtree_server.cost_bands.UNPRICED_PREDICATE` is now the one copy of it. Use
that rather than re-deriving this expression.

**No retro-pricing.** History keeps its zeros. The token counts on old rows are
trustworthy but the model identity behind them is not, and a fabricated
back-fill would poison the exact trust this change exists to build.

**`budgets.warn_threshold_pct`** (decision 2, 2026-09-05): a cap that only ever
hard-stops is a bad product. The threshold is a percentage of
`monthly_limit_usd` so it cannot drift out of range when the limit moves.
Existing rows get 80. Surfacing it in-app is a later task; this is the column.

`runs.total_cost_usd` is widened but stays `NOT NULL DEFAULT 0`: it is a rollup
that readers sum and compare, and the honest-band reporting a run needs is
T10's three numbers, not a NULL here.
"""

from alembic import op

revision = "0094"
down_revision = "0093"
branch_labels = None
depends_on = None

#: Every rung of `tamtree_sdk.pricing.resolve_cost`. Enforced as a CHECK over
#: `text` rather than a Postgres enum: the ladder is expected to gain rungs
#: (a `catalog`-sourced `model_pricing` row is already planned, T16) and
#: altering a CHECK is a great deal cheaper than altering an enum in use.
COST_SOURCES = ("billed", "listed", "free", "catalog", "unpriced")

_SOURCED = ("usage_ledger", "run_steps")


def _check(table: str) -> str:
    values = ", ".join(f"'{source}'" for source in COST_SOURCES)
    return (
        f"ALTER TABLE {table} ADD CONSTRAINT {table}_cost_source_check "
        f"CHECK (cost_source IS NULL OR cost_source IN ({values}))"
    )


def upgrade() -> None:
    for table in _SOURCED:
        op.execute(f"ALTER TABLE {table} ALTER COLUMN cost_usd TYPE numeric(18,10)")
        op.execute(f"ALTER TABLE {table} ALTER COLUMN cost_usd DROP NOT NULL")
        # Dropping the default too: a caller that says nothing about cost now
        # means "unknown", which is the whole point. Leaving `DEFAULT 0` would
        # have quietly kept writing the zero this migration exists to stop.
        op.execute(f"ALTER TABLE {table} ALTER COLUMN cost_usd DROP DEFAULT")
        op.execute(f"ALTER TABLE {table} ADD COLUMN cost_source text")
        op.execute(_check(table))

    op.execute("ALTER TABLE runs ALTER COLUMN total_cost_usd TYPE numeric(18,10)")

    op.execute("ALTER TABLE budgets ADD COLUMN warn_threshold_pct smallint NOT NULL DEFAULT 80")
    op.execute(
        "ALTER TABLE budgets ADD CONSTRAINT budgets_warn_threshold_pct_check "
        "CHECK (warn_threshold_pct BETWEEN 1 AND 100)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE budgets DROP CONSTRAINT IF EXISTS budgets_warn_threshold_pct_check")
    op.execute("ALTER TABLE budgets DROP COLUMN IF EXISTS warn_threshold_pct")

    op.execute("ALTER TABLE runs ALTER COLUMN total_cost_usd TYPE numeric(12,6)")

    for table in _SOURCED:
        op.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {table}_cost_source_check")
        op.execute(f"ALTER TABLE {table} DROP COLUMN IF EXISTS cost_source")
        # An unpriced row becomes a zero again on the way down — the old column
        # has no way to say anything else. This is lossy and cannot not be.
        op.execute(f"UPDATE {table} SET cost_usd = 0 WHERE cost_usd IS NULL")
        op.execute(f"ALTER TABLE {table} ALTER COLUMN cost_usd SET DEFAULT 0")
        op.execute(f"ALTER TABLE {table} ALTER COLUMN cost_usd SET NOT NULL")
        op.execute(f"ALTER TABLE {table} ALTER COLUMN cost_usd TYPE numeric(12,6)")
