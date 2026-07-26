"""DP-H/H11 — the declared plugin set (O2) and what each component booted with.

Two instance-scoped tables, one idea (D-H8): the operator *declares* which
third-party plugin distributions the deployment should be running, and each
component *reports* what it actually loaded, so convergence is proven by
comparing two hashes rather than assumed from a successful deploy.

**Neither table has `workspace_id`, and that is deliberate** — every other
DP-G/DP-H table has one, so a reviewer will look for it here. Plugins are a
property of the *deployment*, not of a tenant (SEC-G1: code is installed at
image build and loaded at boot, for every workspace at once), so a
workspace-scoped desired state would be a claim the deployment cannot honour.
No `workspace_id` means no RLS policy either; access is controlled entirely by
the §10.1 grants below.

`plugin_set_revisions` is **append-only by grant**, the SEC-H1 posture: the app
role may SELECT and INSERT and holds no UPDATE or DELETE, so the desired
state's history *is* the change record. `set_hash` is stored rather than
recomputed on read because it is what a booted component's report is compared
against — a stored hash makes a historical row still answerable after the
normalization rules change, which a computed one would silently rewrite.

`plugin_set_boot_reports` is one row per component (`api`, `worker`), upserted
at boot. It is a current-state view, not history — the history is in
`audit_log`'s `plugin.inventory` rows, which now carry the same hash. The
reason the rollout view reads *this* table rather than those rows: instance
audit rows are invisible to the app role by construction (migration 0036 —
the `tenant_isolation` policy never matches a NULL workspace, and
`instance_events` is INSERT-only), and widening that to serve a read would
weaken SEC-H1 for a convenience.
"""

from alembic import op

revision = "0055"
down_revision = "0054"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE plugin_set_revisions (
          id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
          -- Sorted, normalized, pinned pip requirement lines ('name==version').
          requirements jsonb NOT NULL,
          -- sha256 over the normalized sorted lines (plugin_set.plugin_set_hash).
          set_hash text NOT NULL,
          -- The operator's one-liner ("add acme-source 1.2.0"). Never null:
          -- an empty string is a missing note, not an unknown one.
          note text NOT NULL DEFAULT '',
          -- The acting principal ('user:<uuid>', 'system:<name>') — the same
          -- vocabulary audit_log.actor uses, not a users FK: a revision must
          -- outlive the account that wrote it.
          created_by text NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE plugin_set_boot_reports (
          -- The boot surface that reported: 'api' | 'worker'. One row each —
          -- replicas of one component run one image, so the last boot wins and
          -- a divergent replica shows up as a hash that keeps changing.
          component text PRIMARY KEY,
          set_hash text NOT NULL,
          -- The installed lines behind the hash, so the rollout view can say
          -- *what* differs and not only *that* something does.
          requirements jsonb NOT NULL,
          booted_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )

    # §10.1 ownership map (explicit, never GRANT ALL).
    # Desired state: written over the admin API (app role), read by the rollout
    # view and the export CLI. No UPDATE/DELETE — append-only by grant.
    op.execute("GRANT SELECT, INSERT ON plugin_set_revisions TO tamtree_app")
    # Boot reports: both components write their own at boot; the API reads all
    # of them for the rollout view. The engine role never reads the desired
    # state — a worker must not make decisions from it, only report facts.
    op.execute("GRANT SELECT, INSERT, UPDATE ON plugin_set_boot_reports TO tamtree_app")
    op.execute("GRANT INSERT, UPDATE ON plugin_set_boot_reports TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE INSERT, UPDATE ON plugin_set_boot_reports FROM tamtree_engine")
    op.execute("REVOKE SELECT, INSERT, UPDATE ON plugin_set_boot_reports FROM tamtree_app")
    op.execute("REVOKE SELECT, INSERT ON plugin_set_revisions FROM tamtree_app")
    op.execute("DROP TABLE IF EXISTS plugin_set_boot_reports")
    op.execute("DROP TABLE IF EXISTS plugin_set_revisions")
