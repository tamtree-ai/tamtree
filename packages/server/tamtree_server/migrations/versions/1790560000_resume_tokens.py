"""§17.13 step suspension (cloud-functions F2): `resume_tokens`.

A step that waits for something outside Tamtree — a Cloud Function calling
back, a Wait node "until a webhook is called" — suspends: its activity returns,
the workflow waits for a `resume_step` signal, and the one public route
`POST /webhook/resume/{token}` sends that signal when the callback arrives.
Each row here is one such wait. The planning contract is `02-spec.md` §5.4 in
the `2026-09-28-cloud-functions` changes folder.

**The token is a bearer capability** (`rt_` + 32 random bytes). Only its
sha256 is a lookup key (`token_hash`), so a database read cannot be turned into
a resume. `token_enc` holds the token sealed under the workspace DEK solely so
`$execution.resume_url` can show the same URL twice in one run, which only a
Wait node's token (`wait_webhook`) needs; nothing matches on it. Every other
token is never stored recoverably, which also keeps the worker from having to
mint a workspace's first DEK — `workspace_keys` INSERT is not the engine
role's (0006).

**`workflow_id` is set at `prepared`, and `NOT NULL`.** A step inside a loop or
sub-flow runs in a child workflow (`run-{run_id}-{prefix}`), and a callback can
arrive before the activity that prepared it has returned. The signal target
has to be on the row from the start, or that callback goes to the parent and is
lost (review R5).

Ingress reads it unauthenticated, so it carries the 0090 escape hatch: a
SELECT-only policy keyed by `app.resume_token_hash` (hex), set per transaction
by the resume route alone, so exactly the one requested row becomes readable
before any workspace context exists.

Grants (§10.1), split the way 0053 splits admission from execution:

- `tamtree_engine` (the worker) mints tokens, marks them suspended with the
  node's state, revokes them, and prunes them (§10.4). It never marks one
  spent: that is the route's.
- `tamtree_app` (the webhook role) reads, and may UPDATE only
  `status`/`spent_at`/`spent_webhook_id`/`event_ref` — enough to spend a token
  and nothing more. The worker still owns the run.
- `tamtree_ai` gets nothing: a model has no business reading a callback body's
  whereabouts.
"""

from alembic import op

revision = "1790560000"
# Re-pointed at main's head when main (B8's 1790809559) was merged in: the fork
# is repaired by moving this branch's migration, never the landed one.
down_revision = "1790809559"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE resume_tokens (
          id               uuid PRIMARY KEY,
          workspace_id     uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          run_id           uuid NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
          workflow_id      text NOT NULL,
          node_id          text NOT NULL,
          step_prefix      text NOT NULL DEFAULT '',
          attempt          int NOT NULL,
          purpose          text NOT NULL
            CHECK (purpose IN ('node_callback', 'wait_webhook', 'test_capture')),
          token_hash       bytea NOT NULL UNIQUE,
          token_enc        bytea,
          connection_id    uuid,
          status           text NOT NULL
            CHECK (status IN ('prepared', 'suspended', 'spent', 'revoked', 'expired')),
          state            jsonb CHECK (state IS NULL OR octet_length(state::text) <= 65536),
          expires_at       timestamptz NOT NULL,
          spent_at         timestamptz,
          spent_webhook_id text,
          event_ref        text,
          created_at       timestamptz NOT NULL DEFAULT now(),
          CHECK (purpose <> 'wait_webhook' OR token_enc IS NOT NULL)
        )
        """
    )
    op.execute(
        "CREATE INDEX resume_tokens_workspace_run_idx ON resume_tokens (workspace_id, run_id)"
    )
    # The §5.2 backstop sweep (`prepared` rows older than 1 h) and the §10.4
    # retention prune (30 days past `expires_at`) both scan by time.
    op.execute(
        "CREATE INDEX resume_tokens_prepared_idx ON resume_tokens (created_at)"
        " WHERE status = 'prepared'"
    )
    op.execute("CREATE INDEX resume_tokens_expires_idx ON resume_tokens (expires_at)")

    op.execute("ALTER TABLE resume_tokens ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE resume_tokens FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON resume_tokens USING"
        " (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )
    # The 0090 escape hatch, for the unauthenticated resume route. Policies OR
    # together; with neither setting present the table reads as 0 rows. The
    # route spends the token in the same transaction, which the SELECT policy
    # makes visible to its column-scoped UPDATE.
    op.execute(
        "CREATE POLICY resume_token_hash_lookup ON resume_tokens FOR SELECT USING"
        " (token_hash = decode(NULLIF(current_setting('app.resume_token_hash', true), ''), 'hex'))"
    )
    op.execute(
        "CREATE POLICY resume_token_hash_spend ON resume_tokens FOR UPDATE USING"
        " (token_hash = decode(NULLIF(current_setting('app.resume_token_hash', true), ''), 'hex'))"
    )

    op.execute("GRANT SELECT, INSERT, DELETE ON resume_tokens TO tamtree_engine")
    op.execute("GRANT UPDATE (status, state, workflow_id) ON resume_tokens TO tamtree_engine")
    op.execute("GRANT SELECT ON resume_tokens TO tamtree_app")
    op.execute(
        "GRANT UPDATE (status, spent_at, spent_webhook_id, event_ref) ON resume_tokens"
        " TO tamtree_app"
    )


def downgrade() -> None:
    op.execute(
        "REVOKE UPDATE (status, spent_at, spent_webhook_id, event_ref) ON resume_tokens"
        " FROM tamtree_app"
    )
    op.execute("REVOKE SELECT ON resume_tokens FROM tamtree_app")
    op.execute("REVOKE UPDATE (status, state, workflow_id) ON resume_tokens FROM tamtree_engine")
    op.execute("REVOKE SELECT, INSERT, DELETE ON resume_tokens FROM tamtree_engine")
    op.execute("DROP TABLE resume_tokens")
