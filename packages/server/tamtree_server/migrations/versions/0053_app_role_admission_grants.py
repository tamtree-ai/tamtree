"""SEC-C1 follow-up: give `tamtree_app` the writes the request path performs.

§10.1 assigned `runs`/`flow_versions`/`triggers`/`webhooks` to `tamtree_engine`
and `conversations` to `tamtree_ai`, on the model that only workers write them.
That is not what the product does: the **API** is the admission writer. It
creates the run row for every entry surface (`POST /v1/flows/{id}/run`, the
studio test run, the webhook receiver, the MCP server, a chat message), creates
conversation threads (studio test chat, widget), and owns publish — the
candidate `flow_versions` row, the `flows.active_version_id` move, and the
trigger/webhook registration that follows it.

None of those were granted, so under the role split (Compose and Helm have
always pointed the API at `tamtree_app`; the `make dev` loop joined them when
local dev moved onto the non-owner roles) each failed with
`InsufficientPrivilegeError` at the DB layer. The column-scoped `flows` UPDATE
from 0037/0050 was incomplete in the same way: every one of those statements
also sets `updated_at`, which was never granted, so even draft autosave failed.

Shape follows the 0045 precedent — table-level INSERT/DELETE, but **column-scoped
UPDATE** on the tables where a verb-wide grant would hand the API authority it
must not have. The app role still cannot rewrite a run's `status` (the engine's
lifecycle), a `flow_versions` definition (immutability), a `code_package_sets`
resolution result, or any row's `workspace_id`.

Worker grants are untouched: the engine keeps its writes, so the admission-side
and execution-side writers are additive, not a transfer.
"""

from alembic import op

revision = "0053"
down_revision = "0052"
branch_labels = None
depends_on = None

# Rows the API creates. `runs` + `conversations` already carry the app role's
# DELETE (0023, GDPR erase); INSERT is what admission was missing.
_INSERT = (
    "conversations",
    "runs",
    "flow_versions",
    "triggers",
    "trigger_state",
    "webhooks",
    "change_proposals",
    "code_package_sets",
)

# Deleting a flow from the studio/API removes the flow and the trigger +
# webhook registrations that publish created for it.
_DELETE = ("flows", "triggers", "webhooks")

# Column-scoped UPDATE: exactly the columns a request handler assigns.
_UPDATE = {
    # Chat: bind the thread to its live workflow and stamp activity
    # (`end_user_id` came with 0018).
    "conversations": ("current_workflow_id", "last_active_at", "updated_at"),
    # Rename, move between folders, activate/deactivate, and publish's
    # active-version move (`draft_definition, flow_type, task_queue` from 0037,
    # `managed_by` from 0050 — `updated_at` rides with all of them).
    "flows": ("name", "folder_id", "is_active", "active_version_id", "updated_at"),
    # Publish records the Temporal Schedule id it just created.
    "triggers": ("temporal_schedule_id",),
    # Apply / dismiss a proposal.
    "change_proposals": ("status", "applied_at", "updated_at"),
    # The set INSERT is an upsert that re-opens a previously failed resolve;
    # the resolution *result* stays the engine's to write.
    "code_package_sets": ("status", "error", "updated_at"),
}


def upgrade() -> None:
    op.execute(f"GRANT INSERT ON {', '.join(_INSERT)} TO tamtree_app")
    op.execute(f"GRANT DELETE ON {', '.join(_DELETE)} TO tamtree_app")
    for table, columns in _UPDATE.items():
        op.execute(f"GRANT UPDATE ({', '.join(columns)}) ON {table} TO tamtree_app")


def downgrade() -> None:
    for table, columns in _UPDATE.items():
        op.execute(f"REVOKE UPDATE ({', '.join(columns)}) ON {table} FROM tamtree_app")
    op.execute(f"REVOKE DELETE ON {', '.join(_DELETE)} FROM tamtree_app")
    op.execute(f"REVOKE INSERT ON {', '.join(_INSERT)} FROM tamtree_app")
