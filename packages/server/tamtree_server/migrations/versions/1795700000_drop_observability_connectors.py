"""ee-separation M2: per-workspace trace export leaves the core.

The connectors table `0064` created now belongs to the enterprise edition,
whose own migration chain creates `ee_observability_connectors` and copies this
table's rows across, ids and all (`tamtree-ee` migration `ee_0001`, D23). The
core no longer reads or writes this table, so it is dropped.

**Ordering.** On an install that has connector rows, the enterprise migration
must run *before* this one, or the rows are lost. No public release carried the
feature, so the only such installs are the hosted box and dev machines; the
hosted cutover (X2) runs the enterprise image first.

The downgrade recreates the empty table through `0064`'s own `upgrade`, so a
rollback finds the schema it expects. The rows are not restored.
"""

import importlib.util
from pathlib import Path

from alembic import op

revision = "1795700000"
down_revision = "1795600000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # two-release: the previous release reads this table only with
    # TAMTREE_WORKSPACE_EXPORT on, and the one install with it on moves to the
    # enterprise image (which reads its own table) before taking this release
    # (X2). With the flag off, old code never touches the table.
    op.execute("DROP TABLE IF EXISTS observability_connectors")


def downgrade() -> None:
    path = Path(__file__).with_name("0064_observability_connectors.py")
    spec = importlib.util.spec_from_file_location("_m0064_observability_connectors", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.upgrade()
