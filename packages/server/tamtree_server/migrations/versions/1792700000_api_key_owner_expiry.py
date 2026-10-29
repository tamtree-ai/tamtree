"""Tamtree MCP M1.1 (planning `2026-10-29-tamtree-mcp`): keys carry an owner and an expiry.

A key used to outlive the person who minted it and never expire. Three columns:

- `expires_at` — past it, the key stops verifying. `NULL` keeps today's
  never-expiring behaviour, so every existing key is unchanged.
- `created_by` — the user who minted it. Effective authority is the key's
  scopes intersected with that user's *current* membership role, resolved at
  use. No FK to `users`, matching the credential posture: a deleted user is a
  key that resolves to nobody, which the verifier refuses. `NULL` (every key
  minted before this) skips the role check.
- `mcp_flow_tools` — whether `/v1/mcp` lists one `flow_<slug>` tool per
  published flow (the pre-authoring surface). Defaulted on so existing MCP
  integrations keep their tools; the "Claude / MCP" preset turns it off and
  uses `flows_run` instead.

`tamtree_app` already holds INSERT/UPDATE on `api_keys`, so no grant changes.
"""

from alembic import op

revision = "1792700000"
down_revision = "1792600000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE api_keys ADD COLUMN expires_at timestamptz")
    op.execute("ALTER TABLE api_keys ADD COLUMN created_by uuid")
    op.execute("ALTER TABLE api_keys ADD COLUMN mcp_flow_tools boolean NOT NULL DEFAULT true")


def downgrade() -> None:
    op.execute("ALTER TABLE api_keys DROP COLUMN mcp_flow_tools")
    op.execute("ALTER TABLE api_keys DROP COLUMN created_by")
    op.execute("ALTER TABLE api_keys DROP COLUMN expires_at")
