"""T16: say whether a price-book row is the operator's or the catalog's.

The catalog rung of `resolve_cost` is litellm's public price map, read from the
map bundled in the installed wheel (0095's sibling change pins it, so a worker
start is not a network call). A pinned map goes stale between releases, and the
posture chosen for that is to **refresh it into `model_pricing` on a schedule**
rather than to unpin: the effective book becomes one inspectable table instead
of a number that depends on which wheel a worker happens to be running.

That only works if the two kinds of row can be told apart, for two reasons and
both of them matter:

**A refresh must never overwrite a negotiated rate.** An operator's row is the
whole reason the `listed` rung exists — it is a rate somebody agreed with a
vendor, and a nightly job replacing it with a list price would silently undo
the one piece of pricing Tamtree cannot derive.

**A catalog rate is an estimate and has to keep saying so.** Without this
column, a refreshed row would resolve as `listed`, which `cost_bands` counts as
**exact** — the estimate would be laundered into a precise-looking figure on
every screen. That is the same class of quiet lie as the zero this subproject
exists to kill, so the column feeds straight back into `resolve_cost`: a
`catalog`-sourced row prices at the `catalog` rung, not the `listed` one.

`DEFAULT 'operator'` for the backfill: every row that exists today was either
seeded by 0005 or typed by a person, and both are rates a refresh must leave
alone. Wrong-but-safe in one direction only.
"""

from alembic import op

revision = "0096"
down_revision = "0095"
branch_labels = None
depends_on = None

SOURCES = ("operator", "catalog")


def upgrade() -> None:
    op.execute("ALTER TABLE model_pricing ADD COLUMN source text NOT NULL DEFAULT 'operator'")
    op.execute(
        "ALTER TABLE model_pricing ADD CONSTRAINT model_pricing_source_check "
        f"CHECK (source IN ({', '.join(repr(s) for s in SOURCES)}))"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE model_pricing DROP CONSTRAINT IF EXISTS model_pricing_source_check")
    op.execute("ALTER TABLE model_pricing DROP COLUMN IF EXISTS source")
