"""T3.7 "listen for a test event" — one armed capture per webhook trigger.

Zapier's catch-hook moment is the benchmark for schema capture: copy a URL,
send one real request, and every field of the payload becomes something you can
map. Tamtree could not offer it. A webhook path exists only once a flow is
**published and active** (`webhooks`, registered by `triggers.py`), and the
whole point of the moment is that it happens while you are still *building* —
before there is anything to publish.

So: a **separate, disposable capture path**, not a temporary registration of
the real one. Three reasons it cannot be the real path:

1. A draft flow has no registered path at all, which is exactly the case this
   feature is for.
2. Temporarily registering one would make a half-built flow publicly runnable.
3. On a flow that *is* published, borrowing its live path would either start a
   real run from a test delivery or swallow a real delivery as a test. Both are
   worse than asking the author to paste a second URL for a minute.

A capture **never starts a run**. It stores the body and the (stripped) headers
and answers 200, which is what a sender needs to see to consider the delivery
successful.

Storage: its own table rather than the run tables, because a capture is not a
run — it has no version, no steps, no cost, and it must be readable while the
flow is a draft. One row per arming, so re-arming is an UPDATE of `expires_at`
and a clearing of the payload rather than a growing log: the feature captures
*one* delivery, and keeping every test payload a workspace ever received would
be a slowly filling bucket of somebody's real customer data.

`payload` is deliberately nullable — the armed-but-nothing-yet state is the one
the UI spends its whole life in, and modelling it as "no row" would make
"armed" and "never armed" indistinguishable.

Ingress reads it unauthenticated, so it carries the same escape hatch
`webhooks` has (migration 0004): a SELECT-only policy keyed by
`app.webhook_capture_token`, set per-transaction by the capture route alone, so
exactly the one requested row becomes readable. The token is a uuid7 — the same
≈122 bits of unguessability the webhook paths rely on (SEC-E3).

§10.1 ownership: **owner = `tamtree_engine`**, which is the role `webhooks`
already belongs to and the one both writers here run under — the studio API
that arms a capture and the public ingress that fills it are the same two
processes that register and serve a webhook path. `tamtree_app` gets SELECT so
an operator read is possible; `tamtree_ai` gets nothing, because a model has no
business reading whatever a stranger posted at a URL.
"""

from alembic import op

revision = "0090"
down_revision = "0089"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE webhook_captures (
          id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          flow_id      uuid NOT NULL REFERENCES flows(id) ON DELETE CASCADE,
          node_id      text NOT NULL,
          token        text NOT NULL UNIQUE,
          expires_at   timestamptz NOT NULL,
          armed_at     timestamptz NOT NULL DEFAULT now(),
          captured_at  timestamptz,
          payload      jsonb,
          headers      jsonb,
          content_type text
        )
        """
    )
    # One armed capture per (flow, step): arming again re-uses the row, which is
    # what keeps this from becoming a log of everybody's test payloads.
    op.execute(
        "CREATE UNIQUE INDEX webhook_captures_flow_node_idx"
        " ON webhook_captures (workspace_id, flow_id, node_id)"
    )

    op.execute("ALTER TABLE webhook_captures ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE webhook_captures FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON webhook_captures USING"
        " (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )
    # The 0004 escape hatch, for the unauthenticated capture ingress. Policies
    # OR together; with neither setting present the table reads as 0 rows.
    op.execute(
        "CREATE POLICY webhook_capture_token_lookup ON webhook_captures FOR SELECT USING "
        "(token = current_setting('app.webhook_capture_token', true))"
    )
    op.execute("GRANT SELECT ON webhook_captures TO tamtree_app")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON webhook_captures TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON webhook_captures FROM tamtree_app")
    op.execute(
        "REVOKE SELECT, INSERT, UPDATE, DELETE ON webhook_captures FROM tamtree_engine"
    )
    op.execute("DROP TABLE IF EXISTS webhook_captures")
