"""Version clarity D3a (planning `2026-10-24-version-clarity`): the API may delete eval runs.

Deleting versions takes their finished eval and gate runs with them (settled
2026-10-25: a version is refused only while one is still running). The studio
API connects as `tamtree_engine`, which 0026 gave `SELECT, UPDATE` on
`eval_runs` and 0027 `INSERT` — so this grants `DELETE` too. No table change.
"""

from alembic import op

revision = "1792600000"
down_revision = "1792500000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT DELETE ON eval_runs TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE DELETE ON eval_runs FROM tamtree_engine")
