"""P-TOOLS.1: `mcp_servers.description` — the tools redesign's hero lede
(`changes/2026-08-01-mcp-tools-page-style/implementation-plan.md` §1.2/§5.1).

Mirrors `0066_agent_description`'s rationale but **not** its nullability:
`agents.description` is nullable because the API needs to tell "never
written" from "deliberately blank" for a field that started nullable. This
column starts existing, so there is no "never written" state to preserve —
`NOT NULL DEFAULT ''` lets the frontend treat "no description yet" as one
falsy-string check instead of a null check plus an empty-string check.

**Grant:** `0011_mcp_tools` already grants table-level SELECT/INSERT/UPDATE/
DELETE on `mcp_servers` to `tamtree_app`, so the new column needs nothing
further.

No index: read alongside the server row it belongs to, never filtered or
sorted on.
"""

from alembic import op

revision = "0069"
down_revision = "0068"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE mcp_servers ADD COLUMN description text NOT NULL DEFAULT ''")


def downgrade() -> None:
    op.execute("ALTER TABLE mcp_servers DROP COLUMN description")
