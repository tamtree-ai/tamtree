"""Crew essentials CE4 (planning `2026-10-31-crew-essentials`): built-in tools on an agent version.

`agent_versions.builtin_tools` holds the first-party built-ins this version has
switched on (`web_fetch`, `http_request`, `web_search`, `current_datetime`), one
`{"id": ..., "allow_autonomous": ...}` object per enabled tool. There is no
catalog row behind a built-in: the harness builds its native `ToolSpec` at graph
build, the same way the synthetic `knowledge_search` attachment works, so the
column is the whole of the stored state.

Defaulted to `[]`, so every existing version keeps exactly the tools it had (no
backfill; D5's default-on pair applies to agents created after this).
`tamtree_app` already holds INSERT/SELECT on `agent_versions`, so no grant
changes.
"""

from alembic import op

revision = "1792900000"
down_revision = "1792800000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE agent_versions ADD COLUMN builtin_tools jsonb NOT NULL DEFAULT '[]'::jsonb"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE agent_versions DROP COLUMN builtin_tools")
