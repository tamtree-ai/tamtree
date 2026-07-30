"""D1 (`changes/2026-07-26-trust-experience-uplift`) — the Trust page's
cached AI summary.

One row per workspace, replaced wholesale on every regenerate (`ON CONFLICT
... DO UPDATE`): the page only ever shows the latest summary, never a
history, so there is nothing to gain from an append-only shape here (unlike
`guardrail_events`/`audit_log`). `fingerprint` is the staleness contract
(D3): the window, the counts, the newest log/audit ids and a hash of the
rule configuration it was written from — recomputed on load and compared,
never trusted blindly. `model_profile` is stored alongside so a reviewer
change is a one-column comparison, not a fingerprint decode.

API-only: no worker role ever reads or writes this table (the summary is
generated synchronously inside the request that asks for it, same as the
policy-preview judge call), so only `tamtree_app` gets a grant.
"""

from alembic import op

revision = "0056"
down_revision = "0055"
branch_labels = None
depends_on = None

RLS_TEMPLATE = (
    "ALTER TABLE guardrail_summaries ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE guardrail_summaries FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON guardrail_summaries USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE guardrail_summaries (
          workspace_id uuid PRIMARY KEY REFERENCES workspaces(id) ON DELETE CASCADE,
          summary text NOT NULL,
          fingerprint jsonb NOT NULL,
          model_profile text NOT NULL,
          days int NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    for statement in RLS_TEMPLATE:
        op.execute(statement)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON guardrail_summaries TO tamtree_app")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS guardrail_summaries")
