"""`conversation_messages`: the durable inbox behind a chat (chat run grouping
B1, planning `2026-11-04-chat-run-grouping`, design `02-message-queue-design.md`
§1).

A chat turn is its own run, and a message that arrived while a turn was still
running had nowhere to go: the running crew rejected it and the caller was
handed that turn's run id. Every message a person sends now gets a row here,
whatever happens to it next — delivered to a turn, cancelled, or expired — and
one sent mid-turn waits as `pending` behind a pre-created `queued` run that
the end of the turn (or the sweeper) starts.

- `seq` orders a conversation's messages. It is taken from
  `conversations.next_message_seq` under the routing transaction's existing
  `FOR UPDATE` on the conversation row, the only serialization there is.
- `client_message_id` is the client's idempotency key: a retried POST returns
  the first outcome rather than queuing a second turn.
- `payload` is the `HumanMessage` as sent. `payload_ref` is room for the
  object-store offload of a large one; exactly one of the two is set.
- `run_id` is the run the message is input to. `ON DELETE SET NULL`, so a
  retention or erasure delete of runs never blocks on it; indexed for that.

Not partitioned, like `runs` (one row per turn, not many per run), which keeps
both `UNIQUE` constraints enforceable.

The partial `pending` index is the hot set the advance and the sweeper read; a
row leaves `pending` within seconds, so it stays tiny.

Privacy (P6.8): the conversation FK cascades, so the erasure's `DELETE FROM
conversations` takes the subject's messages with it.

Grants (§10.1): the **app role** routes messages — it inserts them, reads
them, and sets the outcome columns on queue and cancel. The **engine role**
(the worker's `RunStore`, which `CrewActivities` uses) marks a message
delivered, cancelled or expired when a turn consumes, supersedes or outlives
it, and holds the routing writes as well, as it does for `conversations` and
`runs` (0002, 0007): routing runs under it wherever one role serves both.
Neither may rewrite what was sent. The app role also gets the new
`conversations.next_message_seq` column; the engine role's table-wide
`conversations` UPDATE (0007) already covers it.
"""

from alembic import op

revision = "1793300000"
down_revision = "1793200000"
branch_labels = None
depends_on = None

_APP_UPDATE = ("disposition", "run_id", "status", "status_reason")
_ENGINE_UPDATE = (*_APP_UPDATE, "delivered_at")


def upgrade() -> None:
    op.execute("ALTER TABLE conversations ADD COLUMN next_message_seq integer NOT NULL DEFAULT 1")
    op.execute("GRANT UPDATE (next_message_seq) ON conversations TO tamtree_app")
    op.execute(
        """
        CREATE TABLE conversation_messages (
          id                 uuid PRIMARY KEY,
          workspace_id       uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          conversation_id    uuid NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
          seq                integer NOT NULL CHECK (seq > 0),
          client_message_id  text CHECK (char_length(client_message_id) BETWEEN 1 AND 200),
          kind               text NOT NULL CHECK (kind IN ('message', 'decision')),
          payload            jsonb,
          payload_ref        text,
          disposition        text
                             CHECK (disposition IN ('started', 'resumed', 'queued', 'steered')),
          run_id             uuid REFERENCES runs(id) ON DELETE SET NULL,
          status             text NOT NULL DEFAULT 'pending'
                             CHECK (status IN ('pending', 'delivered', 'cancelled', 'expired')),
          status_reason      text,
          created_at         timestamptz NOT NULL DEFAULT now(),
          delivered_at       timestamptz,
          CHECK ((payload IS NULL) <> (payload_ref IS NULL)),
          UNIQUE (conversation_id, seq),
          UNIQUE (conversation_id, client_message_id)
        )
        """
    )
    op.execute(
        "CREATE INDEX conversation_messages_pending_idx"
        " ON conversation_messages (conversation_id, seq) WHERE status = 'pending'"
    )
    op.execute(
        "CREATE INDEX conversation_messages_workspace_created_idx"
        " ON conversation_messages (workspace_id, created_at)"
    )
    op.execute(
        "CREATE INDEX conversation_messages_run_idx"
        " ON conversation_messages (run_id) WHERE run_id IS NOT NULL"
    )
    op.execute("ALTER TABLE conversation_messages ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE conversation_messages FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON conversation_messages USING"
        " (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )
    op.execute("GRANT SELECT, INSERT ON conversation_messages TO tamtree_app")
    op.execute(f"GRANT UPDATE ({', '.join(_APP_UPDATE)}) ON conversation_messages TO tamtree_app")
    op.execute("GRANT SELECT, INSERT ON conversation_messages TO tamtree_engine")
    op.execute(
        f"GRANT UPDATE ({', '.join(_ENGINE_UPDATE)}) ON conversation_messages TO tamtree_engine"
    )


def downgrade() -> None:
    op.execute("DROP TABLE conversation_messages")
    op.execute("REVOKE UPDATE (next_message_seq) ON conversations FROM tamtree_app")
    op.execute("ALTER TABLE conversations DROP COLUMN next_message_seq")
