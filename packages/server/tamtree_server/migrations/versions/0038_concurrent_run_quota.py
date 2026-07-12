"""P9.7 part A: per-workspace concurrent-run quota cap.

`workspaces.max_concurrent_runs` — NULL means "use the instance default"
(`TAMTREE_DEFAULT_MAX_CONCURRENT_RUNS`), 0 means explicitly unlimited.
Every `INSERT INTO runs` admission surface reads it inside its insert
transaction via `tamtree_server.concurrency` (DB source of truth: the live
count is `runs` rows in queued/running, and the engine's terminal
transition IS the decrement). No new grants: every role already holds
table-level SELECT on `workspaces` (0001 gave `tamtree_app` full DML, 0022
gave `tamtree_engine`/`tamtree_ai` SELECT), and table-level grants cover
new columns.
"""

from alembic import op

revision = "0038"
down_revision = "0037"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE workspaces ADD COLUMN max_concurrent_runs integer"
        " CHECK (max_concurrent_runs IS NULL OR max_concurrent_runs >= 0)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE workspaces DROP COLUMN max_concurrent_runs")
