"""`runs (workspace_id, conversation_id, id)`: a conversation's turns (chat run
grouping A1, planning `2026-11-04-chat-run-grouping`).

Every chat message starts its own run, so a conversation is a set of `runs`
rows sharing a `conversation_id`. Three reads walk that set, and until now
nothing indexed it:

- `GET /api/runs?conversation_id=` — a conversation's turns, oldest first;
- `turn` on every chat run the studio serves — `count(*) … AND id <= r.id`,
  the run's position among *all* its conversation's runs;
- `GET /api/runs/grouped` — a conversation's totals and latest turn, for the
  page's conversations only.

`id` is the last key because run ids are uuid7 (time-ordered): the index hands
back a conversation's turns already in order, and the `turn` count is a range
scan. Partial (`IS NOT NULL`), so pipeline runs never enter it.

**Built `CONCURRENTLY`, unlike every index before it.** The earlier ones
(`1789900000`) were on new columns, a build that writes nothing for existing
rows. `conversation_id` is as old as `runs` (0002) and populated, so a plain
build would hold a lock blocking every run insert and status write for as long
as it scans the table. `CONCURRENTLY` cannot run inside a transaction, hence
`autocommit_block()`; `IF NOT EXISTS` makes a retry after an interrupted build
safe — Postgres leaves an `INVALID` index behind then, which the downgrade's
`DROP` clears.
"""

from alembic import op

revision = "1793200000"
down_revision = "1793100000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute(
            "CREATE INDEX CONCURRENTLY IF NOT EXISTS runs_workspace_conversation_idx"
            " ON runs (workspace_id, conversation_id, id) WHERE conversation_id IS NOT NULL"
        )


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("DROP INDEX CONCURRENTLY IF EXISTS runs_workspace_conversation_idx")
