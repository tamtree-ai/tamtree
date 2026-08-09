"""Skills v1.1 follow-up (D-SK4) — `skill_source_refs.source_name`.

The upstream refetch matched the fetched documents against `skills.name`, which
is the *live* name — and `update_skill` rewrites it from edited frontmatter. So
renaming a git-imported skill locally severed its link to the repository: every
later preview/import answered 409 `gone_upstream` while the file sat there
untouched.

This records the frontmatter name the skill was imported under, which no local
edit moves. Nullable and not backfilled: rows written before this migration keep
matching on `skills.name`, which is exactly the behaviour they have today, and
the first re-import fills the column in.

§10.1 ownership is unchanged (owner = server, `tamtree_app` already holds CRUD
on the table), so there are no grants to add.
"""

from alembic import op

revision = "0087"
down_revision = "0086"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE skill_source_refs ADD COLUMN source_name text")


def downgrade() -> None:
    op.execute("ALTER TABLE skill_source_refs DROP COLUMN IF EXISTS source_name")
