"""T2.4 (D-CN8) — the workspace egress policy for Code nodes.

D-CN8 gives each Code node an egress level (`off | allowlist(hosts) | full`),
but a level a flow author picks for themselves is not a control. This table is
the workspace-level bound those per-node choices must fit inside: which hosts
may appear on a node's allowlist, and whether `full` is available at all.

**Absent row = unrestricted**, deliberately. The policy is an opt-in tightening,
so introducing the table cannot break a flow that already runs; a workspace that
wants the bound sets it. `05-security-guardrails.md` accepts the risk at
`network: full` precisely *because* an admin can close it here.

The minimal shape the plan authorises: allowed-host patterns plus whether `full`
is permitted. Not a general policy engine — the WS4 governance policies
(`policies_api.py`) are versioned markdown and had no structured rule type to
extend.

§10.1 ownership: **owner = server** — the app control plane reads and writes it,
and the engine role reads it so a worker can enforce the same bound the editor
enforced at save time. Nothing but the app ever writes.
"""

from alembic import op

revision = "0046"
down_revision = "0045"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE code_egress_policies (
          workspace_id uuid PRIMARY KEY REFERENCES workspaces(id) ON DELETE CASCADE,
          -- Host suffixes a node's allowlist may draw from. Empty = any host may
          -- be listed; the per-node allowlist is still what actually applies.
          allowed_hosts text[] NOT NULL DEFAULT '{}',
          -- Whether a node in this workspace may select `network: full`.
          allow_full boolean NOT NULL DEFAULT true,
          updated_at timestamptz NOT NULL DEFAULT now(),
          updated_by uuid
        )
        """
    )

    # §10.3 RLS template (tenant_isolation on workspace_id, ENABLE + FORCE).
    op.execute("ALTER TABLE code_egress_policies ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE code_egress_policies FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON code_egress_policies USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )

    # §10.1 ownership map (explicit, never GRANT ALL).
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON code_egress_policies TO tamtree_app")
    op.execute("GRANT SELECT ON code_egress_policies TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON code_egress_policies FROM tamtree_engine")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON code_egress_policies FROM tamtree_app")
    op.execute("DROP TABLE IF EXISTS code_egress_policies")
