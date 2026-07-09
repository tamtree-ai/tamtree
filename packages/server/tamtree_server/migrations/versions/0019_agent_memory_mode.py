"""P6.5 `agent_versions.memory_mode` — the per-agent long-term-memory gate.

One column on the immutable version row: `none | conversation | summary |
long_term` (default `long_term`, matching the P6.4 behavior every existing
version already exhibits). The harness gates block-⑤ recall and the
post-conversation extraction on it — `summary`/`long_term` enable both,
`none`/`conversation` turn them off.

No RLS change (existing table), and no grant change: the §10.1 worker roles
already SELECT `agent_versions` table-wide (granted in 0014), which covers the
new column.
"""

from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE agent_versions"
        " ADD COLUMN memory_mode text NOT NULL DEFAULT 'long_term'"
        " CONSTRAINT agent_versions_memory_mode_check"
        " CHECK (memory_mode IN ('none', 'conversation', 'summary', 'long_term'))"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE agent_versions DROP COLUMN IF EXISTS memory_mode")
