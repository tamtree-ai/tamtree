"""Indexes the hot read paths and the flow-delete cascades were missing.

Each one serves a statement that, without it, reads far more of its table
than it returns. `make perf-check` runs every one of these statements on a
synthetic multi-tenant dataset and fails if one goes back to a scan.

- `runs (workspace_id, id)`: the executions list and `/v1` list a
  workspace's runs newest first by id (uuid7, so time order). Without it the
  page walks the global primary key backwards and filters out every other
  workspace's newer runs, so a quiet workspace's first page could read
  the whole table.
- `runs (flow_id)`, `conversations (flow_id)`, `callback_deliveries (run_id)`:
  the `ON DELETE CASCADE` from a flow (and from its runs) deletes by the bare
  foreign key, with no workspace predicate, and the existing composites all
  lead with `workspace_id`. Without these, deleting one flow scans `runs` and
  `conversations` while it holds its locks. `runs (flow_id)` also serves the
  insights "first green" lookup.
- `conversations (workspace_id, end_user_id, flow_id, created_at DESC)`: the
  public widget's "this visitor's latest conversation" on every widget open,
  the end-users list's per-user conversation count, and the end-user merge
  and privacy export, which all find conversations by end user.
- `eval_runs (workspace_id, suite_id, created_at, id)`: a suite's run history
  in the order the list pages it, instead of fetching it all and sorting.

All additive. Built `CONCURRENTLY` (each table is written on the run path);
`IF NOT EXISTS` makes a retry after an interrupted build safe, and the
downgrade's `DROP` clears an `INVALID` index such a build leaves behind.
"""

from alembic import op

revision = "1795700000"
down_revision = "1795600000"
branch_labels = None
depends_on = None

_INDEXES = (
    ("runs_workspace_id_id_idx", "runs (workspace_id, id)"),
    ("runs_flow_id_idx", "runs (flow_id)"),
    ("conversations_flow_id_idx", "conversations (flow_id)"),
    (
        "conversations_end_user_flow_idx",
        "conversations (workspace_id, end_user_id, flow_id, created_at DESC)",
    ),
    ("callback_deliveries_run_id_idx", "callback_deliveries (run_id)"),
    ("eval_runs_suite_created_idx", "eval_runs (workspace_id, suite_id, created_at, id)"),
)


def upgrade() -> None:
    with op.get_context().autocommit_block():
        for name, target in _INDEXES:
            op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} ON {target}")


def downgrade() -> None:
    with op.get_context().autocommit_block():
        for name, _ in reversed(_INDEXES):
            op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
