"""D16 batch 3 — `workspace_runtimes`: which workspaces have an App Runtime,
and what it is currently proving about itself.

The driver landed in batch 2 with a `StaticEndpointResolver` — one address for
the whole deployment, which is the self-host shape and explicitly refused on
hosted multi-tenant, because one address for every workspace is one pod for
every tenant. This table is the other resolver's source of truth: the control
plane's record of *this workspace's* runtime, read on the dispatch path and at
admission.

**Desired state is the row; observed state is the columns.** A row exists
because someone asked for a runtime (the admin surface), and it disappears when
the reconciler has finished tearing the pod down. Everything else — `status`,
`endpoint`, `contract_version`, `isolation` — is the reconciler writing down
what it last saw, which is why those columns are the only ones the engine role
may update (below). Nothing here is a lever an operator pulls by hand and the
cluster obeys; the cluster is the actuator, this is the ledger.

**Why the isolation report is stored rather than probed.** SEC-D3's lift
condition (c) — gVisor `runtimeClass`, default-deny NetworkPolicy, read-only
root, seccomp — is re-evaluated at *admission*, and admission happens on the API
process, which has no business dialing a tenant's pod to ask. So the reconciler,
which does dial it, writes the last `IsolationReport` here as jsonb and
admission reads a row. The consequence is deliberate: a runtime that stopped
meeting the floor keeps admitting work until the reconciler notices, which is
why the reconciler's health interval is a security parameter and not a polling
preference.

`status` is `text` with a CHECK rather than a Postgres enum. The vocabulary
already covers the scale-to-zero states that arrive with the reconciler, and
every reader **fails closed** — only `ready` lifts anything, so an unrecognised
status refuses rather than misbehaves. That makes the constraint documentation
with teeth, and extending it one `DROP/ADD CONSTRAINT` instead of type surgery.

No secret material lands here and none may. The pod's mTLS identity, its scoped
Secret, and the workspace DEK live where they already live; this table holds an
address, a version, four booleans and some integers. A future column carrying
credential bytes would put the runtime's keys in the same database the runtime
is forbidden to reach — see §17.6's "no secret material anywhere on the wire",
which is the same rule one layer down.

§10.1 ownership: **server** owns the migration; `tamtree_app` holds full CRUD
(the admin surface writes desired state), and `tamtree_engine` holds a
**column-scoped** UPDATE over the observed columns only — the reconciler runs as
a workflow in the engine worker, and it has no business rewriting a workspace's
resource limits or its own row's identity. Every runtime role reads: the worker
resolves an endpoint per dispatch, the API resolves the same row at admission.
"""

from alembic import op

revision = "1787519060"
down_revision = "1790340000"
branch_labels = None
depends_on = None

#: The reconciler's half of the row. Kept as a list because the GRANT and the
#: docstring above must not be able to drift apart.
_OBSERVED_COLUMNS = (
    "status",
    "status_reason",
    "endpoint",
    "contract_version",
    "agent_version",
    "image_digest",
    "isolation",
    "last_health_at",
    "last_used_at",
    "updated_at",
)


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE workspace_runtimes (
          -- One runtime per workspace in v1, so the workspace *is* the key.
          -- A second pod for the same tenant is a scaling decision the
          -- reconciler makes behind one endpoint, not a second row: the
          -- resolver asks "where does this workspace execute", and that
          -- question must have exactly one answer at admission time.
          workspace_id uuid PRIMARY KEY REFERENCES workspaces(id) ON DELETE CASCADE,
          status text NOT NULL DEFAULT 'requested',
          CONSTRAINT workspace_runtimes_status_check CHECK (status IN (
            'requested',      -- the row exists; nothing is provisioned yet
            'provisioning',   -- the reconciler is creating or rolling the pod
            'ready',          -- serving, contract known, isolation floor met
            'sleeping',       -- scaled to zero, wakeable (D-RT1 idle window)
            'unhealthy',      -- provisioned but failing health or below floor
            'deprovisioning', -- tearing down; the row leaves when it is gone
            'failed'          -- terminal; an operator has to look
          )),
          -- Operator-legible why, in the words the admin surface will show.
          -- Never a stack trace and never tenant data: this string is rendered
          -- to a workspace admin who cannot see the cluster.
          status_reason text,
          -- gRPC target for edge ⑦ (`dns:///host:port`). Null until the
          -- reconciler has something that answers.
          endpoint text,
          -- The **major** the agent last advertised (§17.6 handshake). Stored
          -- so admission can refuse a runtime this build does not speak to
          -- without opening a channel to find out.
          contract_version integer,
          agent_version text,
          -- Which image is actually running, by digest — the answer to "was the
          -- escape fix rolled out to this tenant" (REM-4).
          image_digest text,
          -- The last `IsolationReport` (§17.6 Health), verbatim. Read as
          -- SEC-D3's condition (c); the floor itself is defined in code, so
          -- tightening it re-evaluates existing rows instead of migrating them.
          isolation jsonb,
          -- D-RT4 defaults: 1 CPU / 1 GB / 5 min. Per-workspace because the
          -- max is a workspace toggle, and because a plan change must not be a
          -- redeploy.
          cpu_millis integer NOT NULL DEFAULT 1000,
          memory_mb integer NOT NULL DEFAULT 1024,
          max_timeout_s integer NOT NULL DEFAULT 300,
          -- D-RT1: idle seconds before the pod is scaled to zero. 5 min default,
          -- per-workspace override, which is the entire decision made settable
          -- rather than argued about.
          idle_gc_seconds integer NOT NULL DEFAULT 300,
          last_health_at timestamptz,
          last_used_at timestamptz,
          requested_by uuid REFERENCES users(id) ON DELETE SET NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    # The reconciler's sweep: rows that need it, ordered by how stale they are.
    # Partial on the states that are actually actionable — a `ready` fleet is
    # the steady state and must not make this index big.
    op.execute(
        "CREATE INDEX workspace_runtimes_actionable_idx"
        " ON workspace_runtimes (status, updated_at)"
        " WHERE status <> 'ready'"
    )

    op.execute("ALTER TABLE workspace_runtimes ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE workspace_runtimes FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON workspace_runtimes USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )

    op.execute("GRANT SELECT ON workspace_runtimes TO tamtree_app, tamtree_engine, tamtree_ai")
    op.execute("GRANT INSERT, UPDATE, DELETE ON workspace_runtimes TO tamtree_app")
    op.execute(
        f"GRANT UPDATE ({', '.join(_OBSERVED_COLUMNS)}) ON workspace_runtimes TO tamtree_engine"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS workspace_runtimes")
