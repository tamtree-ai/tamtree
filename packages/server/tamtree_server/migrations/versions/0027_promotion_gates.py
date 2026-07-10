"""P7.5 promotion gates (WS4): `promotion_gates` + the async-gate version
lifecycle.

A `promotion_gates` row attaches an eval suite to a flow as a publish gate
with a pass `threshold` (default 0.9). Publishing a draft now inserts the
candidate `flow_versions` row un-activated (`status = 'pending_gate'`) and
dispatches the tamtree-system `PromotionWorkflow`, which runs one
`EvalRunWorkflow` per attached suite and — through the `PromotionGateway`
finalize activity — activates the version only when every suite scores
`>= threshold`, else flips it to `'blocked'`. Two new `version_status`
values carry that lifecycle.

`eval_suites.kind` marks a suite as `'policy_compliance'`: workspaces with a
mandatory governance policy (P7.2) get every such suite auto-attached to
every gate, so a policy-violating flow version cannot publish (belt-and-
suspenders with the runtime `policy_compliance` guardrail).

Grants: `promotion_gates` is studio control-plane config (edited in the flow
editor, which runs under `tamtree_engine` like `flows`/`flow_versions`), so
the engine role owns it. The gated publish also stages one `eval_runs` row per
suite from that same studio path, so the engine role gains `eval_runs` INSERT
(0026 gave the app role INSERT for the `/api/eval-suites/{}/run` trigger
endpoint; the engine role had SELECT+UPDATE). The finalize activity activates
the candidate under the worker role, which already holds writes on
`flows`/`flow_versions`/`triggers` (§10.1 WRITE_GRANTS) — no new grants there.
"""

from alembic import op

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None

RLS_TEMPLATE = (
    "ALTER TABLE promotion_gates ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE promotion_gates FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON promotion_gates USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def upgrade() -> None:
    # PG12+: ADD VALUE is transactional as long as the new value is not used
    # in the same transaction — these are only ever used at runtime.
    op.execute("ALTER TYPE version_status ADD VALUE IF NOT EXISTS 'pending_gate'")
    op.execute("ALTER TYPE version_status ADD VALUE IF NOT EXISTS 'blocked'")

    op.execute(
        "ALTER TABLE eval_suites ADD COLUMN kind text NOT NULL DEFAULT 'standard'"
        " CONSTRAINT eval_suites_kind_check CHECK (kind IN ('standard', 'policy_compliance'))"
    )

    op.execute(
        """
        CREATE TABLE promotion_gates (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          flow_id uuid NOT NULL REFERENCES flows(id) ON DELETE CASCADE,
          suite_id uuid NOT NULL REFERENCES eval_suites(id) ON DELETE CASCADE,
          threshold numeric(4, 3) NOT NULL DEFAULT 0.9
            CONSTRAINT promotion_gates_threshold_check CHECK (threshold >= 0 AND threshold <= 1),
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (flow_id, suite_id)
        )
        """
    )
    op.execute(
        "CREATE INDEX promotion_gates_workspace_id_flow_id_idx"
        " ON promotion_gates (workspace_id, flow_id)"
    )

    for statement in RLS_TEMPLATE:
        op.execute(statement)

    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON promotion_gates TO tamtree_engine")
    op.execute("GRANT SELECT ON promotion_gates TO tamtree_ai")

    # The gated publish stages eval runs from the studio (engine-role) path.
    op.execute("GRANT INSERT ON eval_runs TO tamtree_engine")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS promotion_gates")
    op.execute("ALTER TABLE eval_suites DROP COLUMN IF EXISTS kind")
    # version_status enum values stay: Postgres cannot drop enum values.
