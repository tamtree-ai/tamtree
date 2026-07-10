"""P7.7 trace-to-fix: `change_proposals` (WS4).

One row per "propose instruction edit" raised from a run step. A proposal
targets an instruction-bearing string in a flow's **draft**: a node param
(`llm_chat.system_prompt`, …), a crew member's `instructions` inside the
Agent root node's `members` param, or — when the crew root references a
standalone agent — that agent's instructions (`agent_id` recorded; the API
refuses to machine-apply those, because agent edits activate immediately and
would bypass the publish gate; the human applies them on the agent page).

Applying a proposal only rewrites `flows.draft_definition` and never touches
`flow_versions`/`active_version_id` — the change goes live exclusively
through the normal publish + promotion-gate path (P7.5).

- `run_id` is provenance (which run exposed the problem) and survives run
  deletion via ON DELETE SET NULL — a GDPR erase must not take the proposal
  record with it.
- `current_value` snapshots the target's value at proposal time so the apply
  can detect a draft that moved underneath the proposal (409 unless forced)
  and so the UI can render a before/after diff.

Grants: §10.1 files `change_proposals` under the evals/batch group, but they
are written and applied by the studio control plane, which runs under the
engine role (the 0027 `promotion_gates` precedent). Append + status flips
only — no DELETE for any role (dismiss is a status, proposals are a record).
"""

from alembic import op

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE change_proposals (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          flow_id uuid NOT NULL REFERENCES flows(id) ON DELETE CASCADE,
          node_id text NOT NULL,
          param text NOT NULL DEFAULT 'instructions',
          member_name text,
          agent_id uuid,
          run_id uuid REFERENCES runs(id) ON DELETE SET NULL,
          current_value text NOT NULL DEFAULT '',
          proposed_value text NOT NULL,
          rationale text NOT NULL DEFAULT '',
          status text NOT NULL DEFAULT 'open'
            CONSTRAINT change_proposals_status_check
            CHECK (status IN ('open', 'applied', 'dismissed')),
          created_by uuid,
          applied_at timestamptz,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "CREATE INDEX change_proposals_workspace_status_idx"
        " ON change_proposals (workspace_id, status, created_at)"
    )
    op.execute("CREATE INDEX change_proposals_flow_id_idx ON change_proposals (flow_id)")

    op.execute("ALTER TABLE change_proposals ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE change_proposals FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON change_proposals USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )

    op.execute("GRANT SELECT, INSERT, UPDATE ON change_proposals TO tamtree_engine")
    op.execute("GRANT SELECT ON change_proposals TO tamtree_app, tamtree_ai")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS change_proposals")
