"""T3.1 (CN6) — third-party package sets for Code nodes.

A *package set* is the resolved dependency closure a Code node runs against,
identified by `set_hash`: the SHA-256 of the sorted `(name, version)` pairs the
author declared. Rows move `resolving → ready | failed`; `ready` carries the
lockfile — exact versions **and** registry hashes — so a rerun installs the same
bytes rather than whatever the registry serves today (MC-5).

Two design points worth stating here, because the schema is what enforces them:

- **`set_hash` is per (workspace, language, spec)**, and the row is the unit of
  resolution. Two nodes declaring the same packages share one row and one
  resolution; changing a version produces a *different* hash and therefore a new
  row, so an older flow version keeps the closure it was tested against. Nothing
  is ever mutated in place.
- **The row is workspace-scoped even though the on-disk cache is shared.** The
  cache can be shared because every entry is hash-verified against the public
  registry and so contains nothing a tenant authored (TI-3); the *declaration* of
  what a workspace uses is still tenant data, and carries the §10.3 RLS template
  like every other table (I2/TI-1).

§10.1 ownership: **owner = engine.** Sets are created by the flow-save path, and
flow DML has belonged to `tamtree_engine` alone since 0002 — a set exists because
a flow declared it, so it follows the flow's role rather than inventing a second
owner. The engine also updates the row when the async resolution job completes.
`tamtree_app` gets SELECT only: enough for a status surface to report what a
workspace uses, never enough to declare a dependency the flow does not have.
"""

from alembic import op

revision = "0047"
down_revision = "0046"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE code_package_sets (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          -- SHA-256 over the sorted (name, version) pairs as declared.
          set_hash text NOT NULL,
          language text NOT NULL CHECK (language IN ('python','javascript')),
          -- What the author asked for: [{name, version?}, ...]
          spec jsonb NOT NULL,
          -- What it resolved to, lockfile-style: [{name, version, hash}, ...].
          -- Null until status='ready'.
          resolved jsonb,
          status text NOT NULL DEFAULT 'resolving'
            CHECK (status IN ('resolving','ready','failed')),
          error text,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    # One row per (workspace, language, spec): the lookup every save and every
    # execution makes, and the constraint that makes a set shareable between
    # nodes that declared the same thing.
    op.execute(
        "CREATE UNIQUE INDEX code_package_sets_workspace_hash_idx "
        "ON code_package_sets (workspace_id, language, set_hash)"
    )

    # §10.3 RLS template (tenant_isolation on workspace_id, ENABLE + FORCE).
    op.execute("ALTER TABLE code_package_sets ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE code_package_sets FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON code_package_sets USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )

    # §10.1 ownership map (explicit, never GRANT ALL).
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON code_package_sets TO tamtree_engine")
    op.execute("GRANT SELECT ON code_package_sets TO tamtree_app")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON code_package_sets FROM tamtree_app")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON code_package_sets FROM tamtree_engine")
    op.execute("DROP TABLE IF EXISTS code_package_sets")
