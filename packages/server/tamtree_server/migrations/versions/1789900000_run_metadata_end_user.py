"""`runs.metadata` + `runs.end_user_id`: correlate a run with the app that
started it (engine API B1).

Until now the end user hung off the **conversation**, not the run (the
`runstore` terminal rollup reads it through `conversations`), so a pipeline
run triggered from a customer portal carried no identity at all, and an app
had nothing of its own to find its runs by.

- `metadata` — the caller's own correlation keys (`{"customer_id": "c_42"}`),
  capped at admission. GIN (`jsonb_path_ops`) so `GET /v1/runs?metadata.k=v`
  is a containment probe, not a scan.
- `end_user_id` — the `end_users` row an API caller's `end_user_ref` resolved
  to. Same FK shape as `conversations.end_user_id` (0018): ON DELETE SET NULL.
  Indexed on `end_user_id` alone. Deleting an end user (a merge, a privacy
  erasure) cascades that FK with `WHERE end_user_id = $1` and no workspace,
  since referential checks bypass RLS, so a `(workspace_id, …)` index could
  not serve it and every delete would read all of `runs`. The
  `GET /v1/runs?end_user_id=` filter is served too: an end user's id
  belongs to one workspace.

Both indexes are partial (`IS NOT NULL`): only API-started runs set either
column, so studio and chat runs never enter them. They are not built
`CONCURRENTLY`, like every other index here: both columns are new, so the build
is one scan of `runs` that writes nothing for existing rows.

Grants (§10.1): the app role writes both at admission through its existing
table-wide INSERT. `metadata` is never updated afterwards — it records what the
caller said when it started the run. `end_user_id` gets the one column UPDATE
that `conversations.end_user_id` already holds, for the same reason: the
end-user merge re-points every reference from the merged-away identity, and
without it a merge would silently null a person's run history.
"""

from alembic import op

revision = "1789900000"
down_revision = "1789820000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE runs ADD COLUMN metadata jsonb NULL")
    op.execute(
        "ALTER TABLE runs ADD COLUMN end_user_id uuid NULL"
        " CONSTRAINT runs_end_user_fk REFERENCES end_users(id) ON DELETE SET NULL"
    )
    op.execute(
        "CREATE INDEX runs_metadata_gin_idx ON runs USING gin (metadata jsonb_path_ops)"
        " WHERE metadata IS NOT NULL"
    )
    op.execute(
        "CREATE INDEX runs_end_user_id_idx ON runs (end_user_id) WHERE end_user_id IS NOT NULL"
    )
    op.execute("GRANT UPDATE (end_user_id) ON runs TO tamtree_app")


def downgrade() -> None:
    op.execute("REVOKE UPDATE (end_user_id) ON runs FROM tamtree_app")
    op.execute("DROP INDEX runs_end_user_id_idx")
    op.execute("DROP INDEX runs_metadata_gin_idx")
    op.execute("ALTER TABLE runs DROP COLUMN end_user_id")
    op.execute("ALTER TABLE runs DROP COLUMN metadata")
