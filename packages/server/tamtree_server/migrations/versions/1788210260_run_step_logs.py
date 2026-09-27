"""D16 (F) — what the step's code printed, kept where its author can read it.

A Code step and an App step both capture the sandbox's stdout and return it
with the result. Both then handed it to `ctx.logger`, which is the platform's
worker log: an operator's view, not the tenant's. The person who wrote the code
had no way to read their own `print()` back — `docs/extend/apps.md` said so in a
warning box — and "return it instead" was the only advice we could give.

One column, nullable:

* **`logs`** — the captured lines, in order, as a JSON array of strings.

  Nullable rather than `DEFAULT '[]'` for exactly the reason `variables` and
  `items_in` are nullable: three different rows must not be flattened into one
  reading. `NULL` is *never captured* — a row written before this migration, the
  opening `running` upsert, and every step whose node runs no authored code at
  all (a Set, a Branch: there is no stdout to have). `[]` is a measured "this
  code ran and printed nothing". A run view that showed the first as "no output"
  would be telling a Set node's reader something false about a Code node.

  An array rather than `text`: the producer already has lines (`cap_logs` splits
  and tail-trims them), the reader renders lines, and a single blob would make
  both ends re-derive the split — differently, eventually, on the line endings
  of whichever launcher produced it.

Written capped. `capped_logs` (engine `models.py`) keeps the **tail** within 200
lines / 64 KB and prepends a truncation marker when it drops anything. The tail,
not the head, because the last line a failing step printed is the one next to
the failure. The cap exists here for the reason the `variables` cap does: this
is written per step, so an untrimmed dump is that dump on every step of every
run, and no renderer can undo that afterwards.

No index. Every read arrives through `run_steps_run_id_step_index_idx` — the run
detail selects a whole run's steps — and nothing filters or sorts on log text.
Full-text search over run logs is a different feature with a different index,
and adding a GIN index to a partitioned, write-heavy table for a feature nobody
has asked for would cost every step write for nothing.

The table is RANGE-partitioned by `created_at` (0002). `ALTER TABLE ... ADD
COLUMN` on the partitioned parent cascades to every existing partition and is
inherited by every future one. Nullable with no default makes this a
catalog-only, rewrite-free change regardless of partition size.

Grants are unchanged: `GRANT ... ON TABLE` covers columns added later, and the
engine role's write path to `run_steps` is a whole-table grant rather than a
column-scoped one (unlike `app_versions`, whose built half is deliberately
narrower than its authored half).
"""

from alembic import op

revision = "1788210260"
down_revision = "1788123860"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE run_steps ADD COLUMN logs jsonb")


def downgrade() -> None:
    op.execute("ALTER TABLE run_steps DROP COLUMN IF EXISTS logs")
