"""Decision 5: a retried step spends more than once, so the ledger has to be
able to say so.

The defect, exactly. A step's spend was keyed on `(run_id, node_id)` in two
places that disagreed about which attempt won:

- **`usage_ledger`** deduplicated on that pair with `INSERT … WHERE NOT EXISTS`,
  so the **first** attempt's row was written and every later attempt's spend was
  silently dropped — the guard could not tell "Temporal redelivered the same
  activity" from "the node ran again and burned more tokens".
- **`run_steps`** upserted on the same pair with plain assignment, so the
  **last** attempt overwrote the earlier ones.

A node that failed twice and succeeded on the third try therefore spent three
times, ledgered once, and reported once — and the two surviving numbers were
from different attempts. Every figure downstream (budgets, the dashboard, the
run tree, `runs.total_cost_usd`) inherited the under-count.

`attempt` restores the distinction the guard was missing. The dedupe key becomes
`(run_id, node_id, attempt)`: a redelivery of attempt 2 still collapses onto the
row attempt 2 already wrote, while attempt 3 is new spend and is recorded as
such. The number is Temporal's own `activity.info().attempt` — node retries
*are* activity retries (`workflows._retry_policy_for` sets
`maximum_attempts = max_retries + 1`), so the counter is already exactly the
thing being counted, and an attempt lost to a worker crash is counted too,
which is right: those tokens were spent.

`DEFAULT 1` and no backfill. Every existing row is one attempt's worth of spend
under the old key, which is what `1` says. **History keeps its under-count** —
the attempts that were dropped left no trace anywhere to reconstruct them from,
and a fabricated number would be worse than a low one. Only runs from here on
are whole.

The five non-step ledger writers (guardrails, evals, skill generation, the
Composer, code generation, plus knowledge ingest and retrieval) never retry
under a counter and keep writing the default, so their dedupe guard is
unchanged in both key and behaviour.

No new index: `usage_ledger_run_id_node_id_idx` still selects the handful of
rows a `(run_id, node_id)` pair can have, and filtering those few on `attempt`
costs nothing worth a second index on a partitioned, append-only table.
"""

from alembic import op

revision = "0098"
down_revision = "0097"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE usage_ledger ADD COLUMN attempt integer NOT NULL DEFAULT 1")
    op.execute(
        "ALTER TABLE usage_ledger ADD CONSTRAINT usage_ledger_attempt_check CHECK (attempt >= 1)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE usage_ledger DROP CONSTRAINT IF EXISTS usage_ledger_attempt_check")
    op.execute("ALTER TABLE usage_ledger DROP COLUMN IF EXISTS attempt")
