"""`mcp_servers.expects_auth` — the one bit that tells a public server from one
that *lost* its credential (`changes/2026-08-02-mcp-credential-linking/`, D1).

`0016_mcp_server_credential` links a server to a credential with `ON DELETE SET
NULL`, deliberately, so deleting a credential degrades the server to
unauthenticated rather than cascading it away. The cost of that choice is that a
NULL `credential_id` is ambiguous: it means *either* "public, needs no auth" *or*
"had auth and the credential was deleted out from under it". The API was
resolving that ambiguity by guessing "public" — and telling the user so, on a
server that had simply been broken.

One boolean removes the guess. It flips **true** when a credential is attached
and **false** only on a deliberate unlink (an explicit `credential_id: null`
patch, i.e. "this server is public now"). A *deleted* credential leaves it true,
which is exactly the state worth warning about. The asymmetry is the point.

**Backfill** is `credential_id IS NOT NULL`: every currently-linked server
expects auth. This cannot recover a server whose credential is already gone — it
backfills to `false` and reads as public until relinked, which is why the relink
control is offered on every server rather than only on ones we can prove are
broken.

**Grant:** `0011_mcp_tools` already grants table-level SELECT/INSERT/UPDATE/
DELETE on `mcp_servers` to `tamtree_app`; a new column needs nothing further.

No index: read alongside the server row, never filtered or sorted on.
"""

from alembic import op

revision = "0070"
down_revision = "0069"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE mcp_servers ADD COLUMN expects_auth boolean NOT NULL DEFAULT false")
    op.execute("UPDATE mcp_servers SET expects_auth = true WHERE credential_id IS NOT NULL")


def downgrade() -> None:
    op.execute("ALTER TABLE mcp_servers DROP COLUMN expects_auth")
