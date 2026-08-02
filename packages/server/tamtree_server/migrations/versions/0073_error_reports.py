"""D-E7: `error_reports` — the operator's view of a run failure.

The activity error boundary (T1.3) shows a tenant a sanitized sentence and an
`ERR-` reference when a failure is ours. This is what that reference resolves
to: the exception class, the full traceback, the exception chain, and the run
coordinates. Capture-once, then sanitize — the row is written *before* the
boundary re-raises, so an error is never lost in exchange for not leaking it.

**No tenant RLS policy, deliberately.** Every other workspace-scoped table
here carries `tenant_isolation`; this one does not, and no tenant role gets
any grant. Tracebacks routinely contain tenant data — the incident that
motivated this had the failing SQL's *parameters* in its traceback — so the
rows are readable only by the migration owner (operators, via `tamtree errors
show`). `workspace_id` is here to *scope a triage query*, not to authorize a
read. The absence of a policy is the access control.

**One row per attempt, not per failure.** A transient that flapped and then
succeeded leaves no trace anywhere else; if only the final attempt were
recorded, the interesting failures would be exactly the invisible ones. Rows
sharing a `run_id` are one run's retry history.

`ref` is the primary key rather than a surrogate: it is already unique
(uuid7-derived), already time-ordered, and it is the string a customer pastes
into a support ticket. A second key would only be a second thing to join on.

No FK to `runs`: the boundary must be able to record a failure that happened
*before* a run row was written, or after one was deleted, and a report that
cannot be inserted is a report that goes missing at the worst moment. Same
reasoning for every column but `ref` being nullable-ish in spirit — the
capture path never fails on a missing coordinate.

Retention: swept by the §10.4 housekeeping pass at
`TAMTREE_ERROR_REPORT_RETENTION_DAYS` (default 90). These are debugging aids
with tenant data in them, not an audit log.
"""

from alembic import op

revision = "0073"
down_revision = "0072"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE error_reports (
          ref text PRIMARY KEY,
          code text NOT NULL,
          category text NOT NULL,
          workspace_id uuid,
          run_id uuid,
          activity text,
          attempt int NOT NULL DEFAULT 1,
          exception_class text NOT NULL,
          -- The *raw* exception text. Never shown to a tenant.
          message text NOT NULL,
          traceback text NOT NULL,
          context jsonb NOT NULL DEFAULT '{}'::jsonb,
          created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    # Triage reads: "everything that failed on this run" and "every platform
    # fault in this workspace since Tuesday".
    op.execute("CREATE INDEX error_reports_run_idx ON error_reports (run_id, created_at DESC)")
    op.execute(
        "CREATE INDEX error_reports_triage_idx"
        " ON error_reports (workspace_id, category, created_at DESC)"
    )
    # The retention sweep scans by age across every workspace.
    op.execute("CREATE INDEX error_reports_created_idx ON error_reports (created_at)")

    # No grant at all for `tamtree_app` — the API must not be able to serve a
    # traceback to a tenant even by accident (D-E8's dev-mode toggle reads
    # through the owner connection, not the request-path role).
    # INSERT plus the DELETE the §10.4 retention sweep runs as — but never
    # SELECT: the worker captures and expires, it never reads a traceback back.
    op.execute("GRANT INSERT, DELETE ON error_reports TO tamtree_engine, tamtree_ai")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS error_reports")
