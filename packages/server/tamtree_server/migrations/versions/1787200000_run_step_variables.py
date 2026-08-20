"""§6.7 — what the run remembered when this step ran.

`$vars` travels on every dispatch and on the workflow state, and it is written
by Set Variable and read by every expression. None of it was ever persisted, so
a finished run could not answer the one question run state is for: *what was
`retries` when the loop stopped?* The engine knew; nothing wrote it down.

One column, nullable:

* **`variables`** — the run's variables as of the **end of this step**, as a
  full snapshot rather than a delta. A snapshot because the question is asked of
  a *step* — "what was true when this ran" — and answering it from deltas puts a
  fold over every preceding row on every reader. The cost is that an unchanging
  variable repeats on every row, which `capped_variables` bounds (D4: 32 KB per
  snapshot, 1 KB per value) and which is the cheaper of the two mistakes.

  Nullable rather than `DEFAULT '{}'` for the reason `items_in` is nullable:
  a row whose state was never captured — every row written before this
  migration, and the opening `running` upsert of every row written after — must
  read as *unknown*, not as *this run had no variables*. `{}` here is a real,
  measured "the flow declares none".

No index. Every read arrives through `run_steps_run_id_step_index_idx` — the
run detail selects a whole run's steps and the pane groups them client-side —
and nothing filters or sorts on a variable. The architect analysis §3.3 wants a
typed runs-list filter with a GIN index, but that is a different screen reading
a different column, and adding an unused GIN index to a partitioned,
write-heavy table now would cost every step write for nothing.

The table is RANGE-partitioned by `created_at` (0002). `ALTER TABLE ... ADD
COLUMN` on the partitioned parent cascades to every existing partition and is
inherited by every future one, so the partition list needs no separate pass.
Nullable with no default makes this a catalog-only, rewrite-free change on
Postgres 11+ regardless of partition size.

Grants are unchanged: the column lands on a table whose privileges are already
set, and `GRANT ... ON TABLE` covers columns added later.
"""

from alembic import op

revision = "1787200000"
down_revision = "1787098341"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE run_steps ADD COLUMN variables jsonb")


def downgrade() -> None:
    op.execute("ALTER TABLE run_steps DROP COLUMN IF EXISTS variables")
