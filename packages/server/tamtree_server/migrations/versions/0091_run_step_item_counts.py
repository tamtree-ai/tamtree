"""S2 — what a step received, what it emitted, and where it went.

A run today can say a step succeeded in 7 ms and cost nothing. It cannot say
that 50 items went in and 2 came out, which is the one reading that finds where
a flow stopped doing work. `items in → out` down a run's steps locates the
break without opening a single one of them; nothing on the wire or in this
table carried it.

Three columns, all nullable:

* **`items_in` / `items_out`** — the counts the engine already has at persist
  time (it sums the same dicts to derive `emitted_ports`). Nullable rather than
  `DEFAULT 0` on purpose: a step whose count was never measured — every row
  written before this migration, and the opening `running` upsert of every row
  written after it — must read as *unknown*, not as *emitted nothing*. A `0`
  here is a real, measured zero, and the run tree draws the two differently.

* **`ports`** — the per-port breakdown of `items_out`, `{"true": 2,
  "false": 3}`. This is the column that lets a branch state what it did instead
  of having the UI infer it from whether the downstream step started, which is
  a heuristic that cannot distinguish "no items took this branch" from "this
  branch has nothing wired to it". A port that emitted nothing keeps its `0`
  entry, so an absent key means no such port, not an empty one.

No index. Every read of these arrives through
`run_steps_run_id_step_index_idx` — the run detail selects a whole run's steps
and groups them client-side — and nothing filters or sorts on a count.

The table is RANGE-partitioned by `created_at` (0002). `ALTER TABLE ... ADD
COLUMN` on the partitioned parent cascades to every existing partition and is
inherited by every future one, so the partition list needs no separate pass.
All three are nullable with no default, which makes this a catalog-only
rewrite-free change on Postgres 11+ regardless of how large the partitions are.

Grants are unchanged: the columns land on a table whose privileges are already
set, and `GRANT ... ON TABLE` covers columns added later.
"""

from alembic import op

revision = "0091"
down_revision = "0090"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE run_steps ADD COLUMN items_in int")
    op.execute("ALTER TABLE run_steps ADD COLUMN items_out int")
    op.execute("ALTER TABLE run_steps ADD COLUMN ports jsonb")


def downgrade() -> None:
    op.execute("ALTER TABLE run_steps DROP COLUMN IF EXISTS ports")
    op.execute("ALTER TABLE run_steps DROP COLUMN IF EXISTS items_out")
    op.execute("ALTER TABLE run_steps DROP COLUMN IF EXISTS items_in")
