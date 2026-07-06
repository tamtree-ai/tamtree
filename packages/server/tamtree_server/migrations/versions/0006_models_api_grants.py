"""P4.1 models API grants — amends the §10.1 write-grant map:

- the studio surface runs as `tamtree_app` and now owns writes to
  `model_profiles` and the global `model_pricing` price book;
- the engine/ai worker roles read `workspace_keys` (created in 0001) to
  decrypt model credentials on the worker side (P4.2 model calls).
"""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT INSERT, UPDATE, DELETE ON model_profiles TO tamtree_app")
    op.execute("GRANT UPDATE ON model_pricing TO tamtree_app")
    op.execute("GRANT SELECT ON workspace_keys TO tamtree_engine, tamtree_ai")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON workspace_keys FROM tamtree_engine, tamtree_ai")
    op.execute("REVOKE UPDATE ON model_pricing FROM tamtree_app")
    op.execute("REVOKE INSERT, UPDATE, DELETE ON model_profiles FROM tamtree_app")
