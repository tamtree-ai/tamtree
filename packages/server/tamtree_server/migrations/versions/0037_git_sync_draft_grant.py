"""P9.6 Git sync: the one draft-column grant the app role lacked.

`import_workspace` upserts a whole workspace by name — for flows that already
exist it rewrites the **draft** (`draft_definition` + its derived routing
columns), where a template install only ever INSERTs new flows (0035). Flow DML
has belonged to `tamtree_engine` alone since 0002 (§10.1). Grant `tamtree_app`
exactly the columns a draft edit touches — never `active_version_id`, so
activation/publish stays engine-only (the WS4 promotion gate is unbypassable
from the app role, same drafts-only boundary as 0035). `UPDATE flows SET name`
and every other column stay denied (asserted in `test_migration_0002`).
"""

from alembic import op

revision = "0037"
down_revision = "0036"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT UPDATE (draft_definition, flow_type, task_queue) ON flows TO tamtree_app")


def downgrade() -> None:
    op.execute("REVOKE UPDATE (draft_definition, flow_type, task_queue) ON flows FROM tamtree_app")
