"""Digest (planning `2026-10-07-digest-and-workspace-store`, A1): the
`digest` trigger kind and `digest_items`.

An *Add to Digest* step writes one row here and then signals the key's
`DigestWorkflow`; a release claims rows by setting `released_run_id` in the
same transaction that creates the run. The rows are the truth — the workflow
history carries only "an item arrived" — so a lost signal strands nothing the
hourly sweep cannot find (D6), and the trigger panel can list what is waiting.

**Keyed by digest name, not trigger id (D8).** `register_flow_triggers`
deletes and recreates trigger rows on every republish, so a foreign key to
`triggers` would cascade the waiting items away on a routine edit.
Deactivating keeps them for the next activation (D7); deleting the flow that
holds the Digest Trigger deletes them (`delete_flow`, by name), and so does
erasing the workspace (FK cascade).

`source_ref` is the step's idempotency key (`{run}:{step}:{item index}`): a
retried step's second insert is a no-op, so an item is never added twice.

Multi-tenancy (I1): the §10.3 RLS template on `workspace_id`. Grants (§10.1):
the **engine role** inserts (the step), updates (the release's claim) and
deletes (the retention sweep); the **app role** reads, for the trigger panel
and the picker, and deletes, for the privacy erase (R3) which runs on it.

Enum part: `digest` appends to `trigger_kind`, which both `triggers.type` and
`runs.trigger_type` use (append-only, the 0041 precedent).
"""

from alembic import op

revision = "1790900000"
down_revision = "1790570000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ADD VALUE is transactional on PG12+ as long as the value is not used in
    # the same transaction — it is only ever used at runtime.
    op.execute("ALTER TYPE trigger_kind ADD VALUE IF NOT EXISTS 'digest'")

    op.execute(
        """
        CREATE TABLE digest_items (
          id               uuid PRIMARY KEY,
          workspace_id     uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          digest_name      text NOT NULL,
          key_hash         text NOT NULL,
          key              text NOT NULL,
          payload          jsonb NOT NULL
            CHECK (octet_length(payload::text) <= 65536),
          source_ref       text,
          added_at         timestamptz NOT NULL DEFAULT now(),
          released_run_id  uuid,
          released_at      timestamptz,
          CHECK ((released_run_id IS NULL) = (released_at IS NULL))
        )
        """
    )
    # The workflow's reads: the waiting rows of one key, oldest first.
    op.execute(
        "CREATE INDEX digest_items_waiting_idx ON digest_items"
        " (workspace_id, digest_name, key_hash, added_at)"
        " WHERE released_run_id IS NULL"
    )
    # The sweep: stranded waiting rows by age, released rows past retention.
    op.execute("CREATE INDEX digest_items_added_idx ON digest_items (added_at)")
    op.execute(
        "CREATE INDEX digest_items_released_idx ON digest_items (released_at)"
        " WHERE released_at IS NOT NULL"
    )
    op.execute(
        "CREATE UNIQUE INDEX digest_items_source_ref_idx ON digest_items"
        " (workspace_id, source_ref) WHERE source_ref IS NOT NULL"
    )

    op.execute("ALTER TABLE digest_items ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE digest_items FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON digest_items USING"
        " (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )

    op.execute("GRANT SELECT, INSERT, DELETE ON digest_items TO tamtree_engine")
    op.execute("GRANT UPDATE (released_run_id, released_at) ON digest_items TO tamtree_engine")
    op.execute("GRANT SELECT, DELETE ON digest_items TO tamtree_app")


def downgrade() -> None:
    op.execute("REVOKE SELECT, DELETE ON digest_items FROM tamtree_app")
    op.execute("REVOKE UPDATE (released_run_id, released_at) ON digest_items FROM tamtree_engine")
    op.execute("REVOKE SELECT, INSERT, DELETE ON digest_items FROM tamtree_engine")
    op.execute("DROP TABLE digest_items")
    # The 'digest' trigger_kind value stays: Postgres cannot drop enum values.
