"""Version clarity C2a (planning `2026-10-24-version-clarity`): `flow_edit_locks`.

One editor at a time, on the n8n 2.x model: the editor tab that opens a flow
for editing takes its lock and renews it every 20 s while the author is
active; everyone else sees the canvas read-only until the lock is released or
goes stale (no renewal for 45 s). A draft write from a session that doesn't
hold a live lock gets 423. Writers with no editor session — `tamtree push`,
template import, `/v1` — never take the lock; the stale-save check (C3)
covers them.

One row per flow, at most. A stale row is treated as free and overwritten by
the next acquire, so nothing sweeps them.

Postgres rather than Redis (settled 2026-10-25): the 423 check runs inside the
draft write's own transaction, under the flow-row lock `record_draft_revision`
already takes, and it must not fail open the way the Redis rate limiter does.

Multi-tenancy (I1): the §10.3 RLS template on `workspace_id`; the flow FK
cascades. Grants (§10.1): the studio's request roles — the **engine role** and
the **app role** — read and write rows.
"""

from alembic import op

revision = "1792400000"
down_revision = "1792300000"
branch_labels = None
depends_on = None

_ROLES = ("tamtree_engine", "tamtree_app")


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE flow_edit_locks (
          flow_id       uuid PRIMARY KEY REFERENCES flows(id) ON DELETE CASCADE,
          workspace_id  uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          user_id       uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          session_id    text NOT NULL CHECK (char_length(session_id) BETWEEN 1 AND 100),
          acquired_at   timestamptz NOT NULL DEFAULT now(),
          renewed_at    timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("ALTER TABLE flow_edit_locks ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE flow_edit_locks FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON flow_edit_locks USING"
        " (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )
    for role in _ROLES:
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON flow_edit_locks TO {role}")


def downgrade() -> None:
    for role in _ROLES:
        op.execute(f"REVOKE SELECT, INSERT, UPDATE, DELETE ON flow_edit_locks FROM {role}")
    op.execute("DROP TABLE flow_edit_locks")
