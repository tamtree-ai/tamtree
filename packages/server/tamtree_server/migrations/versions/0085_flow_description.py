"""`flows.description` — the one field `EntityCard`'s description slot needs.

The `/flows` listing is converging on the shared listing-page shape (skill
`listing-page`), whose `EntityCard` treats `description` as a mandatory slot
with a fixed fallback ("No description yet") — never the first line of some
other field, which is a guess about intent. Flows had no such column, so the
listing could not conform without one.

Nullable, no default: every flow that exists today shows the honest fallback
on day one rather than a generated or backfilled description.
"""

from alembic import op

revision = "0085"
down_revision = "1785892607"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE flows ADD COLUMN description text NULL")


def downgrade() -> None:
    op.execute("ALTER TABLE flows DROP COLUMN description")
