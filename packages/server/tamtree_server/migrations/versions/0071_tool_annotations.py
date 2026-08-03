"""`tools.annotations` — MCP's own `readOnlyHint`/`destructiveHint`/
`idempotentHint`/`openWorldHint` hints, captured at sync instead of discarded
(`changes/2026-08-01-hil-gate-triage/implementation-plan.md` §3.2).

These are self-reported by a possibly-untrusted server (MCP's own spec says
so) and are never used to auto-downgrade `side_effecting` — they only sort
and pre-select a human's bulk-review. Putting them in `approved_snapshot`
also means a server flipping its own claim between syncs now trips rug-pull
detection, which is new and deliberate.

**Trap A backfill (see the plan, same section):** `mcp_sync._snapshots_equal`
is an exact dict comparison of the stored `approved_snapshot` against a
freshly-built one. The moment sync starts emitting an `annotations` key,
every already-synced tool's stored snapshot would mismatch on the very next
sync, flagging the entire existing MCP catalog `pending_review` in one shot —
a self-inflicted outage. Backfilling the same empty-dict default the new code
emits means the first post-upgrade sync compares like with like; `_snapshots_
equal` additionally tolerates a stored snapshot that has no `annotations` key
at all (old shape), for rows this backfill cannot reach for any reason.

**Grant:** `0011_mcp_tools` already grants table-level SELECT/INSERT/UPDATE/
DELETE on `tools` to `tamtree_app`; a new column needs nothing further.

No index: read alongside the tool row, never filtered or sorted on.
"""

from alembic import op

revision = "0071"
down_revision = "0070"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE tools ADD COLUMN annotations jsonb NOT NULL DEFAULT '{}'")
    op.execute(
        "UPDATE tools SET approved_snapshot = approved_snapshot || '{\"annotations\": {}}'::jsonb"
        " WHERE approved_snapshot IS NOT NULL AND NOT (approved_snapshot ? 'annotations')"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE tools DROP COLUMN annotations")
