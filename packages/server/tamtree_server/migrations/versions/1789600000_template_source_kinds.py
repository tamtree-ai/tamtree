"""`template_source_kind` gains `workspace` and `registry` (Wave C, C3).

The enum was written in 0089 when a package could arrive three ways: from the
bundled gallery, from a URL, or from someone's disk. Two more ways have landed
since and both were recording themselves as something they are not.

- **`workspace`** — B3 lets a member install a template this workspace
  published. `_install_source` had no branch for it, so those installs recorded
  `source_kind = 'file'`: the installs list told people a template came from an
  upload when it came from the workspace catalog. Provenance that reads wrong
  is worse than provenance that is missing, and this is the provenance table.
- **`registry`** — C3 installs a federated entry by its index id, with the
  package bytes checked against the digest the signed index attests to (§02
  §4). It is deliberately not `url`: a URL import is an unattested fetch whose
  whole story is the wizard's security summary, and flattening the two would
  erase the difference at exactly the point someone would want to audit it.

Additive and non-destructive: no existing row changes, and nothing reads the
new values until the code above does.
"""

from alembic import op

revision = "1789600000"
down_revision = "1789511035"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # PG12+: ADD VALUE is transactional as long as the new value is not used in
    # the same transaction — it is only ever used at runtime. Same pattern as
    # 0032.
    op.execute("ALTER TYPE template_source_kind ADD VALUE IF NOT EXISTS 'workspace'")
    op.execute("ALTER TYPE template_source_kind ADD VALUE IF NOT EXISTS 'registry'")


def downgrade() -> None:
    # Postgres cannot drop enum values; the two stay. Harmless — a value no
    # writer produces is inert.
    pass
