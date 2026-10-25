"""Version clarity C1 (planning `2026-10-24-version-clarity`): `flow_versions.note`.

Publish asks "What changed?" and the answer is kept on the version, so Version
history can say why each one exists. Optional: null for every version published
before this, and for any publish that leaves it blank. Bounded at 2000
characters — a sentence or a short list, not a changelog.

The note is part of what was published, so it is as immutable as the
definition: the 0031 trigger's frozen-column list gains `note`. A note is
written once, by the INSERT that stages the version.

Grants: none to add — the publish path already holds table-level INSERT on
`flow_versions` (0053, 0065), which covers a new column; nothing UPDATEs it.
"""

from alembic import op

revision = "1792300000"
down_revision = "1792200000"
branch_labels = None
depends_on = None

_FUNCTION_WITH_NOTE = """
        CREATE OR REPLACE FUNCTION flow_versions_immutable() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
          IF NEW.id IS DISTINCT FROM OLD.id
             OR NEW.workspace_id IS DISTINCT FROM OLD.workspace_id
             OR NEW.flow_id IS DISTINCT FROM OLD.flow_id
             OR NEW.version IS DISTINCT FROM OLD.version
             OR NEW.definition IS DISTINCT FROM OLD.definition
             OR NEW.published_by IS DISTINCT FROM OLD.published_by
             OR NEW.note IS DISTINCT FROM OLD.note
             OR NEW.published_at IS DISTINCT FROM OLD.published_at THEN
            RAISE EXCEPTION USING ERRCODE = 'check_violation', MESSAGE =
              'flow_versions rows are immutable (P9.1): only the gate may flip status/eval_score';
          END IF;
          IF NEW.status IS DISTINCT FROM OLD.status
             AND NOT ((OLD.status = 'pending_gate' AND NEW.status IN ('published', 'blocked'))
                      OR (OLD.status = 'published' AND NEW.status = 'archived')) THEN
            RAISE EXCEPTION USING ERRCODE = 'check_violation', MESSAGE = format(
              'invalid flow_versions status transition: %s -> %s', OLD.status, NEW.status);
          END IF;
          IF NEW.eval_score IS DISTINCT FROM OLD.eval_score
             AND OLD.status <> 'pending_gate' THEN
            RAISE EXCEPTION USING ERRCODE = 'check_violation', MESSAGE =
              'flow_versions.eval_score is stamped by the promotion gate and then frozen';
          END IF;
          RETURN NEW;
        END $$
"""

_FUNCTION_WITHOUT_NOTE = """
        CREATE OR REPLACE FUNCTION flow_versions_immutable() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
          IF NEW.id IS DISTINCT FROM OLD.id
             OR NEW.workspace_id IS DISTINCT FROM OLD.workspace_id
             OR NEW.flow_id IS DISTINCT FROM OLD.flow_id
             OR NEW.version IS DISTINCT FROM OLD.version
             OR NEW.definition IS DISTINCT FROM OLD.definition
             OR NEW.published_by IS DISTINCT FROM OLD.published_by
             OR NEW.published_at IS DISTINCT FROM OLD.published_at THEN
            RAISE EXCEPTION USING ERRCODE = 'check_violation', MESSAGE =
              'flow_versions rows are immutable (P9.1): only the gate may flip status/eval_score';
          END IF;
          IF NEW.status IS DISTINCT FROM OLD.status
             AND NOT ((OLD.status = 'pending_gate' AND NEW.status IN ('published', 'blocked'))
                      OR (OLD.status = 'published' AND NEW.status = 'archived')) THEN
            RAISE EXCEPTION USING ERRCODE = 'check_violation', MESSAGE = format(
              'invalid flow_versions status transition: %s -> %s', OLD.status, NEW.status);
          END IF;
          IF NEW.eval_score IS DISTINCT FROM OLD.eval_score
             AND OLD.status <> 'pending_gate' THEN
            RAISE EXCEPTION USING ERRCODE = 'check_violation', MESSAGE =
              'flow_versions.eval_score is stamped by the promotion gate and then frozen';
          END IF;
          RETURN NEW;
        END $$
"""


def upgrade() -> None:
    op.execute(
        "ALTER TABLE flow_versions ADD COLUMN note text"
        " CHECK (note IS NULL OR char_length(note) <= 2000)"
    )
    op.execute(_FUNCTION_WITH_NOTE)


def downgrade() -> None:
    op.execute(_FUNCTION_WITHOUT_NOTE)
    op.execute("ALTER TABLE flow_versions DROP COLUMN note")
