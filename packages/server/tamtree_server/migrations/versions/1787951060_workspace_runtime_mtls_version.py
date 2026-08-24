"""D16 batch 5 (T5.4) — `mtls_resource_version`: the Secret the pod is actually
mounting, as the cluster last reported it.

The App Runtime's isolation floor has six elements. Four of them the pod can
observe about itself and reports in its `IsolationReport`; two it cannot, and
`isolation_shortfall()` says so in as many words — **the per-workspace scoped
Secret and the absence of platform credentials** are "properties of the spec the
reconciler applies, guaranteed at provisioning time rather than asserted at
admission, because a pod claiming it holds no credentials would be believing a
compromised process about its own compromise."

Until this column, that guarantee was a sentence in a docstring. Nothing read
the Secret. This is the reconciler writing down what it found when it did.

**What the version is for, and it is not caching.** The Secret holds the pod's
mTLS identity, and cert-manager rotates it on its own schedule. A mounted Secret
updates in place — but Envoy read those files at boot and will keep serving the
old chain until something restarts it, so a rotation that nobody notices becomes
an expired certificate that nobody notices either, and edge ⑦ goes down for that
tenant at a moment unrelated to any deploy. Recording `resourceVersion` makes
"the Secret changed" a fact the reconciler can *see*, and the next apply carries
it into a pod annotation, which rolls the pod. Overview risk 3's `resourceVersion`
guard, applied to the Secret this design actually has.

**Observed, so it is the engine's to write**, and it joins the column-scoped
grant. That is the same division as `isolation`: the reconciler is the only
thing that dials the cluster, so it is the only thing that may write down what
the cluster said.

Nullable, and null is meaningful: this deployment has never successfully read
the Secret — either nothing inspects one (no `kubectl` configured, the self-host
and dev shape) or the read failed. Neither is a reason to invent a version, and
a `NOT NULL DEFAULT ''` would make "never looked" and "looked, saw nothing" the
same value.
"""

from alembic import op

revision = "1787951060"
down_revision = "1787864660"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE workspace_runtimes ADD COLUMN mtls_resource_version text")
    # Extends the observed half of migration 1787519060's column-scoped grant.
    # `tamtree_app` already holds UPDATE on the whole row.
    op.execute("GRANT UPDATE (mtls_resource_version) ON workspace_runtimes TO tamtree_engine")


def downgrade() -> None:
    op.execute("ALTER TABLE workspace_runtimes DROP COLUMN IF EXISTS mtls_resource_version")
