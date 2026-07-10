"""P7.4 eval runs (WS4): `eval_runs` + the `eval` trigger kind.

One row per `EvalRunWorkflow` execution: which suite ran against which
pinned flow version, its status, the weighted suite score, and the per-case
results (small jsonb — case verdicts plus clipped assertion details; run
payloads stay in the object store behind the child runs). The child runs
themselves are ordinary `runs` rows with `trigger_type = 'eval'` and
`simulate` semantics enforced harness-side (P7.4).

`flow_id` is deliberately un-FK'd (same reasoning as `eval_cases.
source_run_id` in 0025): an eval run is a historical record that must
survive its flow's deletion. `suite_id` cascades — deleting a suite deletes
its history.

Grants: the API creates rows (trigger endpoint) and reads them; the worker
roles flip status and record results (§10.1 names `tamtree_batch`, which
still doesn't exist — the 0022 deviation carries: batch work runs under the
existing worker roles, so they also hold INSERT for the child `runs` rows
they already create for schedules).
"""

from alembic import op

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None

RLS_TEMPLATE = (
    "ALTER TABLE eval_runs ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE eval_runs FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON eval_runs USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def upgrade() -> None:
    # PG12+: ADD VALUE is transactional as long as the new value is not used
    # in the same transaction — it is only ever used at runtime.
    op.execute("ALTER TYPE trigger_kind ADD VALUE IF NOT EXISTS 'eval'")

    op.execute(
        """
        CREATE TABLE eval_runs (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          suite_id uuid NOT NULL REFERENCES eval_suites(id) ON DELETE CASCADE,
          flow_id uuid NOT NULL,
          flow_version int NOT NULL,
          status text NOT NULL DEFAULT 'queued'
            CONSTRAINT eval_runs_status_check
            CHECK (status IN ('queued', 'running', 'succeeded', 'failed')),
          score double precision,
          error text,
          results jsonb NOT NULL DEFAULT '[]'::jsonb,
          created_at timestamptz NOT NULL DEFAULT now(),
          completed_at timestamptz
        )
        """
    )
    op.execute(
        "CREATE INDEX eval_runs_workspace_id_suite_id_idx ON eval_runs (workspace_id, suite_id)"
    )

    for statement in RLS_TEMPLATE:
        op.execute(statement)

    op.execute("GRANT SELECT, INSERT, DELETE ON eval_runs TO tamtree_app")
    op.execute("GRANT SELECT, UPDATE ON eval_runs TO tamtree_engine, tamtree_ai")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS eval_runs")
    # The 'eval' trigger_kind value stays: Postgres cannot drop enum values.
