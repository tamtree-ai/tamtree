"""One tenant table, the way an extension's first migration creates one."""

from alembic import op
from tamtree_server.ext.db import tenant_table_sql

revision = "fake_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE TABLE x_fake_things ("
        " id uuid PRIMARY KEY DEFAULT gen_random_uuid(),"
        " workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,"
        " label text NOT NULL)"
    )
    for statement in tenant_table_sql("x_fake_things"):
        op.execute(statement)


def downgrade() -> None:
    op.execute("DROP TABLE x_fake_things")
