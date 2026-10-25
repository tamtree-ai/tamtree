"""Version clarity C3 (planning `2026-10-24-version-clarity`): an `api` draft source.

The `/v1` PUT used to write `flows.draft_definition` directly — the one draft
write Draft history could not undo (against ADR 0016: an autosave is never the
only copy). It now records its revision like every other writer, and Draft
history names it for what it was: a save over the API, with a key, not a
`tamtree push` and not the editor.

Widens `flow_draft_revisions.source`'s CHECK by one value. Downgrade narrows
it back; any `api` rows are relabelled `push` first, the nearest older word.
"""

from alembic import op

revision = "1792500000"
down_revision = "1792400000"
branch_labels = None
depends_on = None

_OLD = "'editor', 'restore', 'rollback', 'proposal', 'push', 'import', 'baseline'"
_NEW = _OLD + ", 'api'"


def upgrade() -> None:
    op.execute("ALTER TABLE flow_draft_revisions DROP CONSTRAINT flow_draft_revisions_source_check")
    op.execute(
        "ALTER TABLE flow_draft_revisions ADD CONSTRAINT flow_draft_revisions_source_check"
        f" CHECK (source IN ({_NEW}))"
    )


def downgrade() -> None:
    op.execute("UPDATE flow_draft_revisions SET source = 'push' WHERE source = 'api'")
    op.execute("ALTER TABLE flow_draft_revisions DROP CONSTRAINT flow_draft_revisions_source_check")
    op.execute(
        "ALTER TABLE flow_draft_revisions ADD CONSTRAINT flow_draft_revisions_source_check"
        f" CHECK (source IN ({_OLD}))"
    )
