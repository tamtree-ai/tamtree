"""P3.4 (D-K5 groundwork): embedding provenance, and a ledger that can hold a
row for work that happened outside a run.

Two changes, and the second is the one this subproject's plan flagged with a
⛔ checkpoint. Both are additive (BC2) — the second is BC2's single named
exception, and it is a relaxation, so nothing that satisfied the old constraint
stops satisfying the new one.

**`knowledge_bases.embed_model`** records the `provider/model` string a KB's
vectors were actually produced with. `embed_dim` has recorded the width since
0013, which catches the crudest drift (a 768-dim model swapped for a 1536-dim
one drops every old row on the width filter) and misses the dangerous one:
two models of the *same* width produce vectors in unrelated spaces, so
retrieval silently returns nonsense rather than failing. Defaulting to `''`
means "not yet recorded", which the next successful ingest fills in — an
existing KB is therefore unguarded until it next ingests, and guarded after,
with no backfill inventing a fact about vectors nobody can re-derive.

**`usage_ledger.run_id` DROP NOT NULL** so ingestion — which has no pipeline
run — can be accounted for at all. The column has been NOT NULL since 0010
because every writer was a run step; ingest embedding is the first spend that
happens outside one.

⛔ **The audit that gated this found something the plan did not anticipate, and
the fix ships in the same commit as this migration.** Both writers
(`runstore.py`, `host_services.py`) deduplicate with
`WHERE NOT EXISTS (... WHERE run_id = :run_id AND node_id = :node_id)`. Under
three-valued logic `run_id = NULL` is never true, so the guard would silently
stop deduplicating for exactly the rows this migration enables — and the ingest
activity retries three times, so a document that failed after ledgering would be
charged twice. Both predicates are now `IS NOT DISTINCT FROM`, which treats two
NULLs as equal and is unchanged for every non-NULL row. A ledger that
over-counts is worse than one that under-counts, because the P4.9 kill-switch
acts on it.

Also from the audit, recorded so nobody re-derives it: budgets
(`budgets_api`, `runstore.budget_exceeded`, the `v1.py` admission gate) and the
insights totals all `SUM` over the workspace without joining `runs`, so they
include the new rows and are correct with no change. `insights_api._TOP_FLOWS`
inner-joins `runs` and therefore excludes them — right in itself, since ingest
spend belongs to no flow, but it means that tile no longer sums to the totals
beside it.

No index and no backfill. `usage_ledger` has been `PARTITION BY RANGE
(created_at)` since 0010 and 0059's `PartitionMaintenanceWorkflow` owns its
monthly partitions, so this `ALTER` runs against the partitioned parent as one
statement and new rows land in partitions that already exist.
"""

from alembic import op

revision = "0075"
down_revision = "0074"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE knowledge_bases ADD COLUMN embed_model text NOT NULL DEFAULT ''")
    op.execute("ALTER TABLE usage_ledger ALTER COLUMN run_id DROP NOT NULL")


def downgrade() -> None:
    # Restoring NOT NULL would fail against any ingest row this release wrote,
    # so the rows go first. They are spend records rather than state anything
    # reads back, and a downgrade that cannot run is worse than one that drops
    # what only the newer schema could hold.
    op.execute("DELETE FROM usage_ledger WHERE run_id IS NULL")
    op.execute("ALTER TABLE usage_ledger ALTER COLUMN run_id SET NOT NULL")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS embed_model")
