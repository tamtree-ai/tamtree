"""P7.3 eval data model (WS4): `eval_suites` + `eval_cases`.

A suite is a named bundle of cases; a case is an input plus a list of
assertions from the WS4 catalog (validated against `tamtree_evals`'s
discriminated union at the API layer — the jsonb here stores what that
catalog accepted). `weight` feeds the suite score (weighted pass-rate);
`source` records where the case came from (`manual`, seeded from a real
`run` — this task, or `feedback` — P7.6). `source_run_id` is a plain uuid,
not an FK: a seeded case must survive its run's retention delete / GDPR
erase.

`judge_profile_name` on the suite overrides the workspace's
`eval_judge_model_profile` setting (workspaces.settings, managed by the
evals API) for `judge` assertions in that suite.

Grants: the API owns suite/case CRUD; the worker roles read them so the
P7.4 `EvalRunWorkflow` can fan out cases (§10.1 names `tamtree_batch`, which
still doesn't exist — the 0022 deviation carries: batch work runs under the
existing worker roles). `eval_runs` and `promotion_gates` land with P7.4/P7.5.
"""

from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None

TABLES = ("eval_suites", "eval_cases")

RLS_TEMPLATE = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE eval_suites (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name text NOT NULL,
          description text NOT NULL DEFAULT '',
          judge_profile_name text,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (workspace_id, name)
        )
        """
    )

    op.execute(
        """
        CREATE TABLE eval_cases (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          suite_id uuid NOT NULL REFERENCES eval_suites(id) ON DELETE CASCADE,
          name text NOT NULL DEFAULT '',
          input jsonb NOT NULL DEFAULT '{}'::jsonb,
          assertions jsonb NOT NULL DEFAULT '[]'::jsonb,
          weight numeric(8,3) NOT NULL DEFAULT 1
            CONSTRAINT eval_cases_weight_check CHECK (weight > 0),
          source text NOT NULL DEFAULT 'manual'
            CONSTRAINT eval_cases_source_check CHECK (source IN ('manual', 'run', 'feedback')),
          source_run_id uuid,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "CREATE INDEX eval_cases_workspace_id_suite_id_idx ON eval_cases (workspace_id, suite_id)"
    )

    for table in TABLES:
        for statement in RLS_TEMPLATE:
            op.execute(statement.format(table=table))

    for table in TABLES:
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO tamtree_app")
        op.execute(f"GRANT SELECT ON {table} TO tamtree_engine, tamtree_ai")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS eval_cases")
    op.execute("DROP TABLE IF EXISTS eval_suites")
