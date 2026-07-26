"""DP-H/H1 — versions for declarative extensions, and recording what ingest used.

Two columns, one idea (D-H1). `declarative_extensions.version` is the author's
declared version, materialized out of the spec so the refusal rule (a changed
spec whose version did not increase is a 422) can be enforced with one read
rather than a JSON comparison in SQL. `kb_documents.source_version` is the other
half: a consumer *records* the version it resolved, so an ingest that produced
odd documents can be traced to the spec revision that produced them.

**"Version 1" for pre-H1 rows is a retroactive claim.** Any row written before
this migration becomes version 1 — it is the only honest default available (the
spec was authored under no versioning discipline at all), but it means the first
edit after upgrading must bump to 2 even though the row was never really "1".
Rows are expected to be few or absent; the alternative, NULL-as-unversioned,
would put a nullable branch in every comparison forever to describe a state that
lasts one edit.

`source_version` is nullable, deliberately, and means something different:
"not recorded" — pre-H1 documents, and any document whose ingest predates its
first re-run. A default of 1 there would be a claim the server cannot make.

§10.1 ownership is unchanged: both tables keep the grants their creating
migrations gave them, and adding a column to an RLS-protected table does not
alter its policy.
"""

from alembic import op

revision = "0053"
down_revision = "0052"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE declarative_extensions "
        "ADD COLUMN version integer NOT NULL DEFAULT 1 "
        "CONSTRAINT declarative_extensions_version_positive CHECK (version >= 1)"
    )
    # The engine reads this table to resolve a source at ingest time; it now
    # reads one more column of the row it was already selecting.
    op.execute(
        "ALTER TABLE kb_documents ADD COLUMN source_version integer NULL "
        "CONSTRAINT kb_documents_source_version_positive CHECK (source_version >= 1)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE kb_documents DROP COLUMN IF EXISTS source_version")
    op.execute("ALTER TABLE declarative_extensions DROP COLUMN IF EXISTS version")
