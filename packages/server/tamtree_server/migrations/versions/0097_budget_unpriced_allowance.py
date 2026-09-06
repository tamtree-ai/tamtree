"""Decision 1: give the "unpriced rows block a budget" gate the number it needs.

T8 settled decision 1 — a `NULL` cost sums to nothing, so an unpriced model runs
*free* against a cap, which is this subproject's original bug relocated to the
one place it costs real money — and then added no threshold for it. Only the
warn tier (decision 2) landed. This is the missing column.

**A count, not a percentage.** The warn tier is a percentage because it measures
one number against another number of the same kind. Unpriced spend has no
figure at all — that is what makes it unpriced — so the only thing a workspace
can be measured on is *how many calls went unmeasured this month*. The gate
therefore reads "N calls could not be priced", which is also exactly the number
`/api/usage/summary` and the pricing screen already show. One number, one
meaning, three surfaces.

**`DEFAULT 0`, and 0 means off.** The gate is retroactive: a workspace that has
been quietly running an unpriced model all month would find its runs blocked the
moment this deploys, for a condition that was fine yesterday. So it ships as an
allowance the operator raises off zero deliberately, with `docs/ops/model-pricing.md`
saying what it buys. The behaviour is now reachable and explained rather than
silently absent, which is the part that was wrong — `warn_threshold_pct` shipped
with a sensible default and no code, and that helped nobody.

`integer`, not the `smallint` the warn tier uses: a percentage cannot exceed 100
and a call count in a busy month can, and an operator typing a large allowance
should get their allowance, not an overflow.
"""

from alembic import op

revision = "0097"
down_revision = "0096"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE budgets ADD COLUMN unpriced_block_count integer NOT NULL DEFAULT 0")
    op.execute(
        "ALTER TABLE budgets ADD CONSTRAINT budgets_unpriced_block_count_check "
        "CHECK (unpriced_block_count >= 0)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE budgets DROP CONSTRAINT IF EXISTS budgets_unpriced_block_count_check")
    op.execute("ALTER TABLE budgets DROP COLUMN IF EXISTS unpriced_block_count")
