"""P4.4 conversation-routing grants — amends the §10.1 write-grant map:

the `/v1` API surface runs as `tamtree_engine` (it already owns
flows/runs writes) and now also creates `conversations` rows and writes
the §6.9 `current_workflow_id` routing pointer. `tamtree_ai` keeps its
0002 grant for the worker-side `finalize_conversation` clear.
"""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT INSERT, UPDATE ON conversations TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE INSERT, UPDATE ON conversations FROM tamtree_engine")
