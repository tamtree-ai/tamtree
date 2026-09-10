"""Collision dispositions — `template_install_resources.disposition`.

`07 §1` specifies provenance as a `resource_origin` table; `0089` had already
built it under two better names (`template_installs` for the event,
`template_install_resources` for what it produced). The one column that
design lacks is the one A12 needs: whether an install **created** a resource
or **bound to** one the workspace already owned.

The distinction is not cosmetic — it decides what uninstall is allowed to
touch. A `reused` row records that the workspace owned the resource first,
so no lifecycle operation may delete it (`07 §1`); without the column, an
uninstall walking `template_install_resources` would happily delete the
knowledge base the user pointed the template at, documents and all.

`DEFAULT 'created'` is a true backfill rather than a guess: every row that
predates this migration was written by a pipeline that could only create —
reuse had no way to be expressed, because the collision path raised
`resource_exists` instead (`template_io.py`, pre-A12).

`fingerprint` (the other `07 §1` column) is deliberately **not** added here.
Its only consumer is the deferred "modified since install" surface, which
needs a matching recompute-from-the-live-resource routine to compare
against; that routine is D1/D2's to design. A hash written now that nothing
can reproduce later is worse than no hash at all.

Renumbered from `0094` to `0099` when `main` merged into
`feat/templates-catalog` (2026-09-07). The model-cost series had taken `0094`
through `0098` on `main` while this branch was away, and both sides picked
`0094` off `0093` — two files with the same `revision` id. Alembic does not
reject that; it emits `UserWarning: Revision 0094 is present more than once`
and keeps one. The money chain stayed intact to `0098` and this migration
became an unreachable orphan, so `upgrade head` would have succeeded and
simply never created `disposition` — a silent missing column on every fresh
database, which is worse than a failed merge. Git saw no conflict because
the filenames differ. `main` keeps `0094` (five comments in `cost_bands.py` and
`budgets_api.py` cite it by number); this one moves. Re-parenting is safe in
either order — the money migrations never touch
`template_install_resources`.
"""

from alembic import op

revision = "0099"
down_revision = "0098"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE template_install_resources"
        " ADD COLUMN disposition text NOT NULL DEFAULT 'created'"
    )
    op.execute(
        "ALTER TABLE template_install_resources"
        " ADD CONSTRAINT template_install_resources_disposition_check"
        " CHECK (disposition IN ('created', 'reused'))"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE template_install_resources"
        " DROP CONSTRAINT IF EXISTS template_install_resources_disposition_check"
    )
    op.execute("ALTER TABLE template_install_resources DROP COLUMN IF EXISTS disposition")
