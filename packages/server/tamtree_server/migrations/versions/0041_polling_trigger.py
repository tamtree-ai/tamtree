"""P12.1 TR1 polling trigger: the `polling` trigger_kind and `trigger_state`.

`trigger_state` is the durable per-trigger cursor/dedupe/health row — it
serves *every* trigger kind from phase 2 on (imap, form, mcp), not just
polling, so it is named and shaped for that. One row per `triggers` row,
seeded at registration and dropped by the `ON DELETE CASCADE` when the
trigger is deregistered (§10.1: no DELETE grant is needed because rows never
die on their own).

Multi-tenancy (I1): the §10.3 RLS template keyed on `workspace_id`, plus the
§10.1 ownership map — the **engine role** holds SELECT/INSERT/UPDATE (the poll
activity reads config + writes cursor/health; registration, which writes the
engine-owned `triggers` row, seeds this in the same transaction), and the
**app role** holds SELECT only (the phase-2 health UI reads it). No role gets
DELETE; the cascade handles removal.

Plan deviation (recorded, CP-T1): the executor plan (`changes/triggers`,
phase-1 task 1) listed `app role INSERT` "registration seeds the row". That is
dropped — registration writes the engine-owned `triggers` row, so it provably
runs as `tamtree_engine`, and the `trigger_state` seed rides the same engine
transaction. Granting app INSERT would be an unusable privilege that weakens
the ownership map; if a genuine app-role write appears in phase 2 it is a
one-line additive grant (the 0035 precedent).

Enum-only part: `polling` appends to `trigger_kind` (append-only — Postgres
cannot drop enum values, the 0026/0032 precedent).
"""

from alembic import op

revision = "0041"
down_revision = "0040"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # PG12+: ADD VALUE is transactional as long as the new value is not used
    # in the same transaction — it is only ever used at runtime.
    op.execute("ALTER TYPE trigger_kind ADD VALUE IF NOT EXISTS 'polling'")

    op.execute(
        """
        CREATE TABLE trigger_state (
          trigger_id     uuid PRIMARY KEY REFERENCES triggers(id) ON DELETE CASCADE,
          workspace_id   uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          cursor         jsonb NOT NULL DEFAULT '{}'::jsonb,
          seen_keys      text[] NOT NULL DEFAULT '{}',
          last_fire_at   timestamptz,
          last_status    text,
          last_error     text,
          last_sample    jsonb,
          fired_count    bigint NOT NULL DEFAULT 0,
          filtered_count bigint NOT NULL DEFAULT 0,
          updated_at     timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX trigger_state_workspace_id_idx ON trigger_state (workspace_id)")

    # §10.3 RLS template (tenant_isolation on workspace_id, ENABLE + FORCE).
    op.execute("ALTER TABLE trigger_state ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE trigger_state FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON trigger_state USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )

    # §10.1 ownership map (explicit, never GRANT ALL): the engine role runs the
    # poll activity (read config, write cursor/health) and seeds the row during
    # registration (same tx as the engine-owned `triggers` INSERT); the app role
    # reads it for the phase-2 health surface. No DELETE — the FK cascade removes
    # the row when the trigger is deregistered.
    op.execute("GRANT SELECT, INSERT, UPDATE ON trigger_state TO tamtree_engine")
    op.execute("GRANT SELECT ON trigger_state TO tamtree_app")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON trigger_state FROM tamtree_app")
    op.execute("REVOKE SELECT, INSERT, UPDATE ON trigger_state FROM tamtree_engine")
    op.execute("DROP TABLE IF EXISTS trigger_state")
    # The 'polling' trigger_kind value stays: Postgres cannot drop enum values.
