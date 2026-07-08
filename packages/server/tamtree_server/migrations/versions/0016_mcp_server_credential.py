"""MCP server auth (WS2, P5.2/P5.3): link an MCP server to a stored credential
so authed servers (API key / bearer / OAuth2) can be consumed as tools.

The secret itself lives in the envelope-encrypted `credentials` table; the
server row only references it. `ON DELETE SET NULL` so removing a credential
degrades the server to unauthenticated rather than cascading it away.
"""

from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE mcp_servers ADD COLUMN credential_id uuid"
        " REFERENCES credentials(id) ON DELETE SET NULL"
    )
    op.execute("CREATE INDEX mcp_servers_credential_id_idx ON mcp_servers (credential_id)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS mcp_servers_credential_id_idx")
    op.execute("ALTER TABLE mcp_servers DROP COLUMN IF EXISTS credential_id")
