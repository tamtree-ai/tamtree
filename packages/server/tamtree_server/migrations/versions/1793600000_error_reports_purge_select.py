"""`error_reports`: the worker roles may read `ref` and `created_at` (planning
`2026-11-05-crew-chat-answer-delivery`, follow-up seen on a production deployment).

0083 granted the workers INSERT and DELETE but never SELECT, so that a worker
could not read a traceback back. But Postgres asks for SELECT on every column a
DELETE reads in its condition, and the §10.4 retention sweep
(`PostgresErrorReporter.purge_expired`) filters on `created_at` and `ref`. So
the nightly purge failed with `permission denied for table error_reports`, and
reports were never expired.

A column grant on those two only. `traceback`, `message` and `context` stay
unreadable to the workers, and `tamtree_app` still has no grant at all.
"""

from alembic import op

revision = "1793600000"
down_revision = "1793500000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT SELECT (ref, created_at) ON error_reports TO tamtree_engine, tamtree_ai")


def downgrade() -> None:
    op.execute("REVOKE SELECT (ref, created_at) ON error_reports FROM tamtree_engine, tamtree_ai")
