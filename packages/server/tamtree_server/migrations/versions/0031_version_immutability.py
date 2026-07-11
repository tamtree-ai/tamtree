"""P9.1 versioning invariants (§WS1/§WS7), enforced in the database.

The two P9.1 acceptance invariants become BEFORE triggers so no code path —
present or future, any role — can violate them:

1. **`flow_versions` rows never mutate.** The frozen fields (`definition`,
   `version`, `flow_id`, `workspace_id`, `published_by`, `published_at`)
   reject every UPDATE. `status` may only take the lifecycle transitions the
   P7.5 promotion gate performs — `pending_gate → published`,
   `pending_gate → blocked` — plus `published → archived` (reserved);
   `eval_score` is stamped once, in the same UPDATE as the `pending_gate`
   flip, and is frozen afterwards. Same-value UPDATEs pass (the gate finalize
   activity is retried by Temporal and must stay idempotent). A rollback
   never touches the old row — it *republishes* the old definition as a new
   candidate version through the gate (`publishing.py`).

2. **`flows.active_version_id` only ever points at a `published` row.** A
   candidate that is `pending_gate` or `blocked` can never be activated by
   any writer. The EXISTS probe runs under the caller's RLS context
   (`app.workspace_id` is set in every writer path — API tx helpers, the
   promotion gateway, seed).

DELETE stays allowed on both tables: flow deletion cascades its history and
GDPR/workspace erase must work — immutability targets mutation, not
retention.
"""

from alembic import op

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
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
    )
    op.execute(
        "CREATE TRIGGER flow_versions_immutable BEFORE UPDATE ON flow_versions"
        " FOR EACH ROW EXECUTE FUNCTION flow_versions_immutable()"
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION flows_active_version_published() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
          IF NEW.active_version_id IS NOT NULL
             AND (TG_OP = 'INSERT'
                  OR NEW.active_version_id IS DISTINCT FROM OLD.active_version_id)
             AND NOT EXISTS (
               SELECT 1 FROM flow_versions v
               WHERE v.id = NEW.active_version_id AND v.status = 'published'
             ) THEN
            RAISE EXCEPTION USING ERRCODE = 'check_violation', MESSAGE =
              'flows.active_version_id must reference a published flow_versions row (P9.1)';
          END IF;
          RETURN NEW;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER flows_active_version_published BEFORE INSERT OR UPDATE ON flows"
        " FOR EACH ROW EXECUTE FUNCTION flows_active_version_published()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS flows_active_version_published ON flows")
    op.execute("DROP FUNCTION IF EXISTS flows_active_version_published()")
    op.execute("DROP TRIGGER IF EXISTS flow_versions_immutable ON flow_versions")
    op.execute("DROP FUNCTION IF EXISTS flow_versions_immutable()")
