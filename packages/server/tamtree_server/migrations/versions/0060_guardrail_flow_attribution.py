"""OB2-T7: which flow a guardrail decision came from.

`guardrail_events` (0022) records the run and step a verdict fired in, but not
the flow — so "PII redaction fired 40 times today" could not be resolved to
*which* flow, and no per-flow-version comparison was possible at all. Every
question the trust layer is about ("did the new version of this flow start
tripping the policy detector?") needs the pair, and OB2-T9's drift alert is
keyed on it.

Nullable, both of them: a decision can legitimately have no flow — the record
already allows a verdict outside a run — and backfilling the rows written
before this migration would mean inventing attribution the log never had. A
reader must treat NULL as "unattributed", never as a flow.

`ALTER TABLE ... ADD COLUMN` on the partitioned parent propagates to every
partition, and the same is true of the index (Postgres creates the partitioned
index and one per partition), so no per-month DDL here. The index leads with
`workspace_id` and ends with `created_at`, matching the shape every read of
this table already has (RLS predicate + §10.4 window bound).
"""

from alembic import op

revision = "0060"
down_revision = "0059"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE guardrail_events ADD COLUMN flow_id uuid")
    op.execute("ALTER TABLE guardrail_events ADD COLUMN flow_version int")
    op.execute(
        "CREATE INDEX guardrail_events_flow_idx"
        " ON guardrail_events (workspace_id, flow_id, flow_version, created_at)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS guardrail_events_flow_idx")
    op.execute("ALTER TABLE guardrail_events DROP COLUMN IF EXISTS flow_version")
    op.execute("ALTER TABLE guardrail_events DROP COLUMN IF EXISTS flow_id")
