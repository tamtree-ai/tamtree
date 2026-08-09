"""Skills from private repositories — `skill_source_refs.credential_id`.

A skill imported from a private git repository could only ever be fetched once:
the import ran off the request body (which carried `https://token@host/...`)
while the *stored* `repo_url` is redacted, so every later check-upstream and
update fetched anonymously and failed with "could not reach". This gives that
credential somewhere real to live — a binding to the envelope-encrypted
`credentials` table, resolved server-side at each fetch. The secret itself never
comes near this table; only the id does.

Nullable, no backfill: NULL means "public repository, or imported before this
existed", and both take exactly the path they take today.

**No foreign key to `credentials`, deliberately** — and note this *differs* from
`0016_mcp_server_credential`, which does declare `REFERENCES credentials(id) ON
DELETE SET NULL`. That table is written through a pluggable `CredentialProvider`
(`tamtree.credential_providers`; `envelope` is the v1 default but a Vault-backed
provider would keep no row here at all), so a hard FK would make a non-Postgres
provider impossible. Integrity comes from resolve-or-422 at the point of use.
The consequence is intentional: force-deleting a bound credential leaves a
dangling id, and the next fetch says the credential this skill was imported with
no longer exists — instead of silently unlinking into an anonymous fetch that
reports "could not reach", which is the failure this whole workstream exists to
end. An `ON DELETE SET NULL` FK would have produced exactly that silence.

The index is what makes the credential delete-guard a lookup rather than a scan;
`0016` adds the identical index on `mcp_servers` for the identical reason.

§10.1 ownership is unchanged (owner = server, `tamtree_app` already holds CRUD on
`skill_source_refs`), and the column joins a table whose RLS policy
(`tenant_isolation` on `workspace_id`) and grants already cover it, so there are
no grants and no policy to add.
"""

from alembic import op

revision = "0088"
down_revision = "0087"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE skill_source_refs ADD COLUMN credential_id uuid")
    op.execute(
        "CREATE INDEX skill_source_refs_credential_id_idx ON skill_source_refs (credential_id)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS skill_source_refs_credential_id_idx")
    op.execute("ALTER TABLE skill_source_refs DROP COLUMN IF EXISTS credential_id")
