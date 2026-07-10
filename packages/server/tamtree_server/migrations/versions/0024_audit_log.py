"""P7.2 governance audit trail: a general workspace-scoped, append-only
`audit_log`.

Governance policies (D12) require every mandatory-policy change — and every
*denied* attempt (an editor trying to detach/downgrade a mandatory policy) —
to leave an audit row (§13). No such table existed; this is the first, and it
is deliberately general so the other callers that have been waiting on it can
write here too: GDPR erase (SEC-H1, P6.8 follow-up), the skill quarantine flip
(P7.8), and API-key changes (P9.3).

Shape: `(actor_user_id, actor_role, action, target_type, target_id, outcome,
metadata)`. `action` is a dotted verb (`policy.create`, `policy.downgrade`,
`policy.delete`); `outcome` is `success | denied`; `metadata` carries the
detail (old/new enforcement, policy name, …). `actor_user_id` is a plain uuid
with no FK so a row survives the actor's account deletion (and GDPR erase).

Append-only (§10.1): INSERT + SELECT for the API role; INSERT for the worker
roles (the system workflows above write from tamtree-system); no UPDATE/DELETE
grant for anyone. Unlike `guardrail_events`/`run_steps`/`usage_ledger` this is
a **plain** table, not RANGE-partitioned — control-plane mutations are
low-volume, and there is no partition-creation workflow yet (the one 0022's
docstring anticipates), so a partitioned table would silently reject inserts
past its pre-created months. If audit volume ever warrants it, partitioning is
a later, isolated migration.
"""

from alembic import op

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None

RLS_TEMPLATE = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE audit_log (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          actor_user_id uuid,
          actor_role text,
          action text NOT NULL,
          target_type text NOT NULL,
          target_id text,
          outcome text NOT NULL DEFAULT 'success'
            CONSTRAINT audit_log_outcome_check CHECK (outcome IN ('success', 'denied')),
          metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
          created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "CREATE INDEX audit_log_workspace_id_created_at_idx "
        "ON audit_log (workspace_id, created_at DESC)"
    )
    op.execute(
        "CREATE INDEX audit_log_target_idx ON audit_log (workspace_id, target_type, target_id)"
    )

    for statement in RLS_TEMPLATE:
        op.execute(statement.format(table="audit_log"))

    # Append-only: no UPDATE/DELETE grant for any role (§10.1). The API writes
    # control-plane audit rows; the worker roles write from tamtree-system
    # workflows (skill scan P7.8, GDPR erase).
    op.execute("GRANT SELECT, INSERT ON audit_log TO tamtree_app")
    op.execute("GRANT INSERT ON audit_log TO tamtree_engine, tamtree_ai")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS audit_log")
