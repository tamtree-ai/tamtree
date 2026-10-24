"""Draft history (planning `2026-10-23-draft-history`, H1): `flow_draft_revisions`.

The editor autosaves about 1.2 s after every edit, and `flows.draft_definition`
is a single column every write overwrites — so an accidental clear was saved
before anyone noticed and there was no way back after a reload. Every write to
the draft now also records a revision here (`draft_history.record_draft_revision`):
*an autosave is never the only copy.*

Editor saves are coalesced into checkpoints: the newest row is updated in place
(`definition`, `summary`, `updated_at`) while the same person keeps editing,
within 5 minutes, and the save removes nothing. Every other source inserts. A
flow's first recorded write first inserts its existing draft as `baseline` —
there is no bulk backfill.

Retention (settled 2026-10-23): everything for 30 days, then the last revision
of each day up to 90 days; the newest revision of a flow is never pruned.
Pruned on insert, per flow — no sweep.

Multi-tenancy (I1): the §10.3 RLS template on `workspace_id`; the flow FK
cascades, so deleting a flow or erasing the workspace takes its history.
Grants (§10.1): both draft writers — the **engine role** (studio save,
rollback, proposals) and the **app role** (git sync and template import, which
already hold the draft-column grant, 0037) — read, insert, prune, and update
only the columns a checkpoint moves.
"""

from alembic import op

revision = "1792200000"
down_revision = "1792100000"
branch_labels = None
depends_on = None

_ROLES = ("tamtree_engine", "tamtree_app")


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE flow_draft_revisions (
          id             uuid PRIMARY KEY,
          workspace_id   uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          flow_id        uuid NOT NULL REFERENCES flows(id) ON DELETE CASCADE,
          definition     jsonb NOT NULL,
          source         text NOT NULL CHECK (source IN (
                           'editor', 'restore', 'rollback', 'proposal', 'push', 'import',
                           'baseline')),
          author_id      uuid REFERENCES users(id) ON DELETE SET NULL,
          summary        jsonb NOT NULL DEFAULT '{}'::jsonb,
          restored_from  uuid REFERENCES flow_draft_revisions(id) ON DELETE SET NULL,
          created_at     timestamptz NOT NULL DEFAULT now(),
          updated_at     timestamptz NOT NULL DEFAULT now(),
          CHECK ((source = 'restore') OR (restored_from IS NULL))
        )
        """
    )
    # The list (newest first) and the checkpoint rule's "newest row" read.
    op.execute(
        "CREATE INDEX flow_draft_revisions_flow_idx ON flow_draft_revisions (flow_id, id DESC)"
    )

    op.execute("ALTER TABLE flow_draft_revisions ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE flow_draft_revisions FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON flow_draft_revisions USING"
        " (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )

    for role in _ROLES:
        op.execute(f"GRANT SELECT, INSERT, DELETE ON flow_draft_revisions TO {role}")
        op.execute(
            f"GRANT UPDATE (definition, summary, updated_at) ON flow_draft_revisions TO {role}"
        )


def downgrade() -> None:
    for role in _ROLES:
        op.execute(
            f"REVOKE UPDATE (definition, summary, updated_at) ON flow_draft_revisions FROM {role}"
        )
        op.execute(f"REVOKE SELECT, INSERT, DELETE ON flow_draft_revisions FROM {role}")
    op.execute("DROP TABLE flow_draft_revisions")
