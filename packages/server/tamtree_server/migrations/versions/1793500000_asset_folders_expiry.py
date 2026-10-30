"""knowledge-plugins H1: asset folders and per-asset expiry.

- `folder`: the folder an asset sits in, or NULL for the library's top level.
  A folder is a name, the way an object-store prefix is: it exists while
  something is in it, and moving a file is a change to this column, never to
  its bytes (`storage_key` stays per-asset, so the orphan sweep and every
  `BinaryRef` already handed out keep working).
- `expires_at`: when the asset leaves the library on its own. The hourly expiry
  sweep moves it to the trash then, and the trash purge deletes it after the
  usual window. Knowledge uploads set it to 24 hours (ADR D1: the original is
  not kept once it has been indexed). NULL — every existing row — never expires.

Also the merge point for the two heads `origin/main` brought in on 2026-10-30
(`a5545d8f`): main's `1792700000` (run step source) and this branch's
`1793400000`. Neither touches the other's tables, so the order between them is
immaterial.

The engine role's table-level `SELECT, INSERT` (0044) and `UPDATE (deleted_at)`
(1791000000) already cover what the sweep needs; no new grants.
"""

from alembic import op

revision = "1793500000"
down_revision = ("1793400000", "1792700000")
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE assets ADD COLUMN folder text")
    op.execute("ALTER TABLE assets ADD COLUMN expires_at timestamptz")
    op.execute(
        "ALTER TABLE assets ADD CONSTRAINT assets_folder_name"
        " CHECK (folder IS NULL OR folder ~ '^[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}$')"
    )
    # The folder tiles and the folder filter read live rows by folder.
    op.execute(
        "CREATE INDEX assets_workspace_folder_idx ON assets (workspace_id, folder)"
        " WHERE deleted_at IS NULL AND folder IS NOT NULL"
    )
    # The expiry sweep reads only live rows that carry an expiry.
    op.execute(
        "CREATE INDEX assets_expiry_idx ON assets (expires_at)"
        " WHERE deleted_at IS NULL AND expires_at IS NOT NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS assets_expiry_idx")
    op.execute("DROP INDEX IF EXISTS assets_workspace_folder_idx")
    op.execute("ALTER TABLE assets DROP CONSTRAINT IF EXISTS assets_folder_name")
    op.execute("ALTER TABLE assets DROP COLUMN IF EXISTS expires_at")
    op.execute("ALTER TABLE assets DROP COLUMN IF EXISTS folder")
