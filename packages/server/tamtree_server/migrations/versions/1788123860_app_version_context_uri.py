"""D16 batch 6 — where an App version's bytes actually are.

`1788037460`'s own docstring says it: "an App's *code* is tenant content and
lives in the object store behind `content_hash`". Nothing wrote it there. The
publish route decoded the tree, validated it, hashed it — and dropped it, so
every published version named bytes that existed nowhere. Pipeline B would have
had nothing to build, and the git-sync kind would have cloned a repository in
order to throw it away.

`context_uri` closes that. It is part of the **authored** half of a version, not
the built half: it is written by the same INSERT that writes the manifest and
the content hash, it is covered by the same "no UPDATE at all" grant, and it is
deliberately **not** added to the engine's column-scoped UPDATE. Pipeline B
reads this column; it does not get to move an App's source out from under a
version somebody pinned.

**Why a column when the key is derivable.** `ws/{workspace}/apps/{app}/{hash}`
is a convention, and a convention is a thing two components can come to spell
differently — the builder would reconstruct a key the publisher wrote, and a
change to either spelling would be a silent 404 at build time. A column is the
publisher stating where it put them, once.

Nullable, because an instance booted without an object store (dev, tests) can
still publish and the refusal belongs where the bytes are needed: Pipeline B
refuses a version with no context rather than the API refusing every publish on
a box that has no store.
"""

from alembic import op

revision = "1788123860"
down_revision = "1788037460"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE app_versions ADD COLUMN context_uri text")


def downgrade() -> None:
    op.execute("ALTER TABLE app_versions DROP COLUMN context_uri")
