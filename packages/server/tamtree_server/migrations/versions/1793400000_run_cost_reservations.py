"""`run_cost_reservations`: a crew step reserves its estimated cost before its
model call (crew step mode S4d, planning `2026-11-05-crew-chat-answer-delivery`,
`05-s4d-cost-reservations.md`, ADR L8).

The CE13 cost cap was read, not reserved: a step started whenever the run's
recorded spend was under the cap, so every agent running at once could spend
one more call. With members as parallel child workflows (S4b) that is one call
per running agent past the cap. Now each step, before its call, reserves its
estimate here in one transaction that first locks the run row
(`SELECT … FOR UPDATE`): recorded spend plus every other live reservation plus
this one must fit under the cap, or the step does not call the model. The
step's usage rows settle it, and its row is deleted.

- `reservation_key` is the step's usage key (`crew-usage:<scope><seq>`), so a
  retried attempt replaces its own reservation rather than adding a second.
- A row a dead worker left is replaced by that step's retry, and holds back
  nothing once the run has ended.
- Not partitioned: a row lives for one step.

Privacy and retention: both FKs cascade, so deleting a run or a workspace takes
its reservations with it.

Grants (§10.1): the **engine role** only. Reserving and settling happen in the
worker's `RunStore`; the app never touches spend.
"""

from alembic import op

revision = "1793400000"
down_revision = "1793300000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE run_cost_reservations (
          workspace_id     uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          run_id           uuid NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
          reservation_key  text NOT NULL CHECK (char_length(reservation_key) BETWEEN 1 AND 512),
          amount_usd       numeric(20, 10) NOT NULL CHECK (amount_usd >= 0),
          created_at       timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (run_id, reservation_key)
        )
        """
    )
    op.execute("ALTER TABLE run_cost_reservations ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE run_cost_reservations FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON run_cost_reservations USING"
        " (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON run_cost_reservations TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON run_cost_reservations FROM tamtree_engine")
    op.execute("DROP TABLE run_cost_reservations")
