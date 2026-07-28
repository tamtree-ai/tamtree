"""OB2-T9: guardrail drift alerts — one row per firing rate that has moved.

P7.6 gave online *quality* a drift signal; the trust layer had none. A detector
that starts firing twice as often on a flow is either a regression in that flow
or a change in what is reaching it, and both are things an owner should be told
rather than discover by reading a feed.

**Why a new table, and not `quality_rollups` (0028).** That table is keyed
(workspace, flow, version, day) and carries `avg_score`/`sample_count` — there
is no room for a detector, and adding one would key it on a dimension its own
readers do not group by. The guardrail rate does not need a rollup at all: the
0060 index (`workspace_id, flow_id, flow_version, created_at`) already serves
the two windowed counts, so the only thing that must persist is the *alert
state* — which is exactly what makes the alert edge-triggered, and doubles as
the surface the Trust page reads. One small non-partitioned table, no rollup.

`active` is the edge: a rising edge writes the audit row, a rate that falls
back resolves the alert, and a later re-trip is a new edge (and a new audit
row) rather than a silent continuation.

Attribution is required, not nullable: an alert names the flow version whose
rate moved, so a decision with no flow (OB2-T7 allows it) has nothing to
report. §10.1: the worker writes it (`tamtree_engine`, the guardrail tier's
login), the API reads it.
"""

from alembic import op

revision = "0062"
down_revision = "0061"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE guardrail_drift_alerts (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          detector text NOT NULL,
          flow_id uuid NOT NULL,
          flow_version int NOT NULL,
          active boolean NOT NULL DEFAULT true,
          -- Firings per run, in each window — the comparison as it stood when
          -- the alert last moved, so the surface can say why it tripped.
          rate double precision NOT NULL,
          baseline_rate double precision NOT NULL,
          events int NOT NULL,
          runs int NOT NULL,
          first_alerted_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          resolved_at timestamptz,
          CONSTRAINT guardrail_drift_alerts_key
            UNIQUE (workspace_id, detector, flow_id, flow_version)
        )
        """
    )
    op.execute(
        "CREATE INDEX guardrail_drift_alerts_active_idx"
        " ON guardrail_drift_alerts (workspace_id, active, updated_at DESC)"
    )

    op.execute("ALTER TABLE guardrail_drift_alerts ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE guardrail_drift_alerts FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON guardrail_drift_alerts USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )

    # The tick runs on the worker and needs the upsert (INSERT + UPDATE, which
    # `ON CONFLICT DO UPDATE` also needs SELECT for). The API only reads.
    op.execute(
        "GRANT SELECT, INSERT, UPDATE ON guardrail_drift_alerts TO tamtree_engine, tamtree_ai"
    )
    op.execute("GRANT SELECT ON guardrail_drift_alerts TO tamtree_app")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS guardrail_drift_alerts")
