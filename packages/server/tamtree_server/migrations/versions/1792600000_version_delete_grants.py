"""Version clarity D3a (planning `2026-10-24-version-clarity`): the API may delete versions.

Deleting versions takes their runs and their finished eval and gate runs with
them (settled 2026-10-25: a version is refused only while one is still
running). The API's request connection is `tamtree_app` in deployment
(`runtime_database_url`), which has `DELETE` on `runs`, `run_events`, `assets`
and `eval_runs` but, until now, only `INSERT` on `flow_versions` — so this
grants it `DELETE` there. The studio tests (and a single-role box) run the
control plane as `tamtree_engine`, which 0002 gave `DELETE` on `flow_versions`
but 0026/0027 only `SELECT, INSERT, UPDATE` on `eval_runs`: this grants that
too. Grants only, no table change.
"""

from alembic import op

revision = "1792600000"
down_revision = "1792500000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT DELETE ON flow_versions TO tamtree_app")
    op.execute("GRANT DELETE ON eval_runs TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE DELETE ON eval_runs FROM tamtree_engine")
    op.execute("REVOKE DELETE ON flow_versions FROM tamtree_app")
