"""authz-framework A5: projects become a boundary.

Two changes, both groundwork for per-project grants (ADR 0027):

- **`membership_role` gains `none`**, a role holding no permissions (decision
  AD8). A member who reaches the workspace only through project grants is
  stored as `none`, so removing the enterprise policy leaves them seeing
  nothing rather than the whole workspace as a `viewer`. The core's member
  route accepts it only when the registered policy is resource-scoped.
  A new enum value cannot be used in the transaction that adds it, so it is
  added in an autocommit block; `IF NOT EXISTS` makes a retry harmless. The
  same enum types `workspace_invites.role`; invites keep refusing `none` in
  the API.
- **Folder invariant (R4): a folder tree lives in one project.** Each
  non-root folder's `project_id` is set to its root's. No studio screen sets
  projects yet, so this is expected to change no rows; the count is logged.

Downgrade: Postgres cannot drop an enum value, so the value stays (a
documented no-op); the data fix is not reversible and needs no reversal.
"""

import logging

from alembic import op
from sqlalchemy import text

revision = "1794800000"
down_revision = "1794700000"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.runtime.migration")


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE membership_role ADD VALUE IF NOT EXISTS 'none'")

    result = op.get_bind().execute(
        text(
            "WITH RECURSIVE tree(id, root_project) AS ("
            "  SELECT id, project_id FROM folders WHERE parent_id IS NULL"
            "  UNION ALL"
            "  SELECT f.id, t.root_project FROM folders f JOIN tree t ON f.parent_id = t.id"
            ")"
            " UPDATE folders SET project_id = tree.root_project"
            " FROM tree WHERE folders.id = tree.id AND folders.parent_id IS NOT NULL"
            " AND folders.project_id IS DISTINCT FROM tree.root_project"
        )
    )
    logger.info(
        "folder invariant: %s non-root folder(s) moved to their root's project", result.rowcount
    )


def downgrade() -> None:
    # Postgres has no DROP VALUE for an enum; `none` stays. Nothing to undo.
    pass
