"""Flow tests: a per-flow `flow_tests` suite, `fixture` cases, draft eval runs.

Step Workbench 2.1 (D3: test cases are stored with evals, widened to
understand workflows; no parallel table).

- **`eval_suites.flow_id`** (FK to `flows`, `ON DELETE CASCADE`): set exactly
  for the new `flow_tests` kind, the one suite a flow owns ("Tests · <flow>").
  It is created on demand the first time the flow saves a case and deleted
  with the flow. Shared suites keep `flow_id = NULL` and behave as before.
- **Name uniqueness narrows to shared suites.** `UNIQUE (workspace_id, name)`
  would make two flows with the same name clash on "Tests · <name>"; a flow's
  own suite is unique per flow instead.
- **`eval_cases.fixture`** (`FlowFixture` v1, validated by `tamtree_evals`): a
  workflow case's trigger items, mocks by port, variables and live list. The
  API requires it for a `flow_tests` case; NULL for a conversation case.
- **`eval_cases.source`** gains `attempt` (saved from a bench attempt, D11)
  and `synthetic` (generated inputs, 4.1/9.2), so provenance stays honest.
- **`eval_runs.definition_ref`** (a draft snapshot when `flow_version = 0`)
  and **`case_ids`** (NULL = the whole suite): an eval run against the draft,
  on a chosen subset of cases.

Grants follow 0025/0065: the API owns CRUD; worker roles read, and keep the
UPDATE on `eval_runs` they already had. The new columns ride the tables'
existing grants.
"""

from alembic import op

revision = "1791300000"
down_revision = "1791210000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE eval_suites ADD COLUMN flow_id uuid REFERENCES flows(id) ON DELETE CASCADE"
    )
    op.execute("ALTER TABLE eval_suites DROP CONSTRAINT eval_suites_kind_check")
    op.execute(
        "ALTER TABLE eval_suites ADD CONSTRAINT eval_suites_kind_check"
        " CHECK (kind IN ('standard', 'policy_compliance', 'flow_tests'))"
    )
    op.execute(
        "ALTER TABLE eval_suites ADD CONSTRAINT eval_suites_flow_tests_scoped"
        " CHECK ((kind = 'flow_tests') = (flow_id IS NOT NULL))"
    )
    op.execute(
        "CREATE UNIQUE INDEX eval_suites_one_flow_tests_per_flow"
        " ON eval_suites (flow_id) WHERE kind = 'flow_tests'"
    )
    op.execute("ALTER TABLE eval_suites DROP CONSTRAINT eval_suites_workspace_id_name_key")
    op.execute(
        "CREATE UNIQUE INDEX eval_suites_workspace_id_name_shared"
        " ON eval_suites (workspace_id, name) WHERE flow_id IS NULL"
    )

    op.execute("ALTER TABLE eval_cases ADD COLUMN fixture jsonb")
    op.execute("ALTER TABLE eval_cases DROP CONSTRAINT eval_cases_source_check")
    op.execute(
        "ALTER TABLE eval_cases ADD CONSTRAINT eval_cases_source_check CHECK"
        " (source IN ('manual', 'run', 'feedback', 'guardrail', 'attempt', 'synthetic'))"
    )

    op.execute("ALTER TABLE eval_runs ADD COLUMN definition_ref text")
    op.execute("ALTER TABLE eval_runs ADD COLUMN case_ids uuid[]")


def downgrade() -> None:
    op.execute("ALTER TABLE eval_runs DROP COLUMN IF EXISTS case_ids")
    op.execute("ALTER TABLE eval_runs DROP COLUMN IF EXISTS definition_ref")
    op.execute("UPDATE eval_cases SET source = 'manual' WHERE source IN ('attempt', 'synthetic')")
    op.execute("ALTER TABLE eval_cases DROP CONSTRAINT eval_cases_source_check")
    op.execute(
        "ALTER TABLE eval_cases ADD CONSTRAINT eval_cases_source_check"
        " CHECK (source IN ('manual', 'run', 'feedback', 'guardrail'))"
    )
    op.execute("ALTER TABLE eval_cases DROP COLUMN IF EXISTS fixture")
    # A flow's own suite would clash on the restored workspace-wide name rule
    # and has nowhere to live without `flow_id`: it goes, with its cases.
    op.execute("DELETE FROM eval_suites WHERE kind = 'flow_tests'")
    op.execute("DROP INDEX IF EXISTS eval_suites_workspace_id_name_shared")
    op.execute(
        "ALTER TABLE eval_suites ADD CONSTRAINT eval_suites_workspace_id_name_key"
        " UNIQUE (workspace_id, name)"
    )
    op.execute("DROP INDEX IF EXISTS eval_suites_one_flow_tests_per_flow")
    op.execute("ALTER TABLE eval_suites DROP CONSTRAINT eval_suites_flow_tests_scoped")
    op.execute("ALTER TABLE eval_suites DROP CONSTRAINT eval_suites_kind_check")
    op.execute(
        "ALTER TABLE eval_suites ADD CONSTRAINT eval_suites_kind_check"
        " CHECK (kind IN ('standard', 'policy_compliance'))"
    )
    op.execute("ALTER TABLE eval_suites DROP COLUMN IF EXISTS flow_id")
