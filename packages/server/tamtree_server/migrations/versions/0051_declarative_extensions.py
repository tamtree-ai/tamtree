"""DP-G/G5 — `declarative_extensions`: extensions authored as data, not code.

The storage behind the declarative tier (§17.8). A row is a validated resource
spec — today a `KnowledgeSource`, tomorrow whichever families gain the tier —
installed at runtime through the template pipeline. No wheel, no boot restart,
and nothing tenant-authored executes, which is what makes this the one extension
path available on Cloud.

`family` is the entry-point group name rather than a new vocabulary, so the two
tiers name the same families and a lookup can check the registry and this table
with one key. Unique on `(workspace_id, family, name)`: a workspace cannot hold
two sources of the same kind. A clash with a *code* plugin is refused at the API
instead (D-G5 — code wins, and the clash is surfaced, never silent), because the
registry is not visible from a database constraint.

§10.1 ownership: **owner = server**. The app control plane CRUDs it; the engine
role reads it, because resolving a knowledge source at ingest time happens in the
worker. `managed_by` mirrors 0050's flow provenance so a git-sync'd declarative
extension gets the same one-way-compile discipline (B4).
"""

from alembic import op

revision = "0051"
down_revision = "0050"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE declarative_extensions (
          id uuid PRIMARY KEY,
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          -- The §17.8 entry-point group, e.g. 'tamtree.knowledge_sources'. Named
          -- for the group so both tiers key on the same family identifier.
          family text NOT NULL,
          -- The kind/name authors reference — `source_kind` for a knowledge source.
          name text NOT NULL,
          -- The validated resource spec, exactly as authored.
          spec jsonb NOT NULL,
          -- B4 provenance, mirroring flows.managed_by: 'code' means a repo is the
          -- source of truth and the studio must not hand-edit it silently.
          managed_by text NULL CHECK (managed_by IN ('code')),
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (workspace_id, family, name)
        )
        """
    )

    # §10.3 RLS template (tenant_isolation on workspace_id, ENABLE + FORCE).
    op.execute("ALTER TABLE declarative_extensions ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE declarative_extensions FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON declarative_extensions USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )

    # §10.1 ownership map (explicit, never GRANT ALL). The engine only reads:
    # ingest resolves a source kind through this table, and never writes one.
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON declarative_extensions TO tamtree_app")
    op.execute("GRANT SELECT ON declarative_extensions TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON declarative_extensions FROM tamtree_engine")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON declarative_extensions FROM tamtree_app")
    op.execute("DROP TABLE IF EXISTS declarative_extensions")
