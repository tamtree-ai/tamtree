"""P9.3 member provisioning: `workspace_invites` (invite-link model).

An admin mints a single-use invite bound to (email, role); the token is
`tti_<workspace_id>_<secret>` — the workspace rides in the token exactly like
API keys (SEC-A5 pattern), so redemption at register/login can set the RLS
context before any membership exists. Only the SHA-256 `token_hash` is
stored; the plaintext appears once in the create response. Acceptance is a
soft flip (`accepted_at`), revocation likewise (`revoked_at`) — rows survive
for the audit trail. No SMTP dependency: the admin shares the link.
"""

from alembic import op

revision = "0033"
down_revision = "0032"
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
        CREATE TABLE workspace_invites (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          email citext NOT NULL,
          role membership_role NOT NULL,
          token_hash bytea NOT NULL,
          created_by uuid REFERENCES users(id) ON DELETE SET NULL,
          expires_at timestamptz NOT NULL,
          accepted_at timestamptz,
          revoked_at timestamptz,
          created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "CREATE INDEX workspace_invites_workspace_id_idx ON workspace_invites (workspace_id)"
    )
    op.execute("CREATE INDEX workspace_invites_token_hash_idx ON workspace_invites (token_hash)")
    for statement in RLS_TEMPLATE:
        op.execute(statement.format(table="workspace_invites"))
    # The studio API + the auth accept path both run as the app role (§10.1).
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON workspace_invites TO tamtree_app")
    # P9.3 `published_by` name resolution: the versions API joins users for
    # the display name and may run under the worker roles (studio control
    # plane, 0027 precedent). Column-scoped — no email/password reach.
    op.execute("GRANT SELECT (id, display_name) ON users TO tamtree_engine, tamtree_ai")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS workspace_invites")
