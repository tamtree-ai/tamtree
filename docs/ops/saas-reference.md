# SaaS reference architecture

!!! danger "Reference architecture — not a supported product. Validate-only; never applied by CI."
    This describes the infrastructure a hosted Tamtree **would** run on. There is
    no hosted Tamtree to buy, and nothing here is operated by anyone. The
    companion stack (`deploy/tofu/stacks/saas-reference/`) exists to be read and
    validated, not applied.

    It designs **infrastructure**, not product. Billing, entitlements, org
    hierarchy and the admin console live behind the `ee/` boundary and are
    referenced here as interfaces, never designed.

## The split

| | Control plane | Data plane |
|---|---|---|
| What it is | The `ee/` boundary | The OSS Helm chart, **unmodified** |
| Owns | Billing, entitlements, org hierarchy, admin console, tenant lifecycle | Running tenant workloads |
| Designed here | **No** — interfaces only | Yes, as configuration |
| Source | Not in this repository | `deploy/helm/tamtree` |

**The reference must not require forking the chart.** That is the load-bearing
constraint of this whole document, and it is the one worth checking any future
change against: everything the hosted posture needs is either a toggle the chart
already has, or it is an upstream chart issue — not a private patch. A forked
chart means the OSS deployment and the hosted one drift, and the hosted one
stops being a test of the OSS one.

Everything below is reachable from `values.yaml` today. Where it is not, it says
so.

## Pooled tenancy is built from primitives that already ship

The hosted posture's default is **pooled**: many tenants share a cluster, a
database and a worker pool. That is only defensible because the isolation is
enforced at layers that already exist and are already tested.

| Primitive | Where it lives | What it isolates |
|---|---|---|
| **Postgres RLS on `workspace_id`** | migration `0001`, every tenant table | Rows. A query that forgets a filter returns nothing, not someone else's data. |
| **Non-owner runtime roles** | `tamtree_app` / `tamtree_engine` / `tamtree_threads`, SEC-C1 | RLS itself. The app connects as a role **without** `BYPASSRLS`, so the policy cannot be sidestepped by the application. The prod boot refuses a superuser runtime role. |
| **Object-store prefixes** | `ws/{workspace_id}/…` | Artefacts. |
| **Per-workspace run quotas** | `RuntimeContext` concurrency semaphore, §6.5 / MS4 | Fairness. An over-cap activity fails fast with a retryable `WorkspaceBusyError`. |
| **Per-workspace rate limits** | `TAMTREE_CODE_RUN_RATE_PER_MIN`, `TAMTREE_CODE_GEN_RATE_PER_MIN` | The in-editor endpoints, which spend CPU and provider money respectively. |

Note the shape of that list: **four of the five are software fairness, not
hardware separation.** Every tenant shares a process, its memory, its CPU and its
connection slots. That is the honest description of pooled tenancy here, and it
is why the sections below exist.

## What this document actually designs

Three things, which are the delta between "the chart" and "the chart running a
multi-tenant service".

### 1. Per-tier PriorityClasses and KEDA bounds

Pooled tenants share worker pools, so when the cluster is full, something has to
lose. Without PriorityClasses that decision is arbitrary — the kubelet evicts
whatever is convenient.

| Class | Value | Applied to | Rationale |
|---|---|---|---|
| `tamtree-system` | 1000 | `api`, `webhook`, system workers | The control path. If these lose, every tenant is down, not one. |
| `tamtree-dedicated` | 500 | Dedicated-tier worker pools | A tenant paying for its own pool should not be evicted for a pooled one. |
| `tamtree-pooled` | 100 | Shared worker pools | The elastic layer. |

KEDA bounds follow the same logic: pooled pools scale to a non-zero floor so
there is always capacity to accept work, dedicated pools scale **to zero** so an
idle paying tenant costs nothing but its node reservation.

### 2. Egress NetworkPolicy for tenant-executing workloads

The chart ships a default-deny NetworkPolicy (P5.2). The hosted posture tightens
what is allowed out of it, with one correction that is easy to get wrong:

!!! warning "The api pod needs egress too"
    It is tempting to allow egress only from worker pods, on the theory that
    workers are where tenant work runs. That is wrong here. **H4/H5 run
    author-supplied HTTP specs in-process in the `api` pod** — a connector
    definition supplied by a tenant results in an outbound request from the API,
    not from a worker. An egress policy that forgets this breaks connectors with
    a timeout rather than a clear error.

`TAMTREE_EGRESS_BLOCK_PRIVATE` stays **on**, which is what stops a tenant's
flow reaching the cluster's own internal addresses — the metadata service, the
database, another tenant's pod IP. On the hosted posture this is not optional
and there is no per-tenant override.

### 3. The noisy-neighbour story, including what it does not solve

Queue concurrency caps bound how much work one tenant can have in flight. They
do **not** bound the resources that work consumes once admitted, and there is
one shared resource they cannot touch at all:

**Postgres contention is not addressed by any worker-level control.** A tenant
running expensive queries consumes connection slots, buffer cache and IO on an
instance every other tenant shares. Worker-pool partitioning moves *compute*
apart; it leaves the database exactly as shared as it was. That is the signal
that triggers the first scaling seam below, and it is the one to instrument
first.

## The dedicated tier is specified elsewhere and is not built

The paid isolation tier — a tenant with its own worker pool and its own task
queues — is designed in **DP-T** (`changes/2026-07-26-tenant-scoped-pools/`):
`workspaces.queue_prefix`, queues shaped `tq-ws-{prefix}-{base}`,
operator-declared pools via `TAMTREE_DEDICATED_QUEUE_PREFIXES`, the application
routing to pools it never creates, and tenant pools scaling to zero.

**As of 2026-07-29 that subproject is planned and unstarted. Nothing of it
exists in the product.** This document depends on that design rather than
inventing a parallel one, and describes it in the future tense on purpose.

!!! danger "What a dedicated pool does and does not buy"
    DP-T commits to publishing this in `docs/cloud-extensibility.md`, and it is
    repeated here because a tier table is exactly where the mistake gets made:

    > A dedicated pool isolates a workspace's **execution** — its runs occupy
    > pods nobody else shares. It does **not** change what code can run: a
    > dedicated pool runs the same image as the shared pool, with the same
    > grants.

    So a dedicated pool is a **noisy-neighbour and resource-isolation** answer.
    It is **not a compromise-isolation** answer. An operator or customer who
    reads it as the latter will make a bad decision, and no tier table in this
    document may imply a security boundary the runtime does not provide.

Two things in the architecture describe a **flow-scoped** version of this
(`isolation: dedicated`, `tq-flow-{id}`, §6.11). That form exists nowhere in
`packages/` and should be read as unimplemented; DP-T's amendment corrects the
spec to the workspace-scoped shape it actually builds.

## What the hosted profile refuses

This is shipped machinery, not a future idea. `TAMTREE_DEPLOYMENT_PROFILE=hosted`
already refuses, today:

| Refused | Where | Why |
|---|---|---|
| Code-node execution | `packages/nodes/tamtree_nodes/code.py` | SEC-D3: the subprocess sandbox is a within-workspace boundary, not a between-tenant one. Multi-tenant Code nodes need the per-tool pod runtime. |
| The in-editor Run Code endpoint | `packages/server/tamtree_server/studio.py` | Same boundary, reached interactively. |
| Curated Media / ffmpeg | `packages/nodes/tamtree_nodes/curated.py` | Shells out to a binary the image does not install, and would run tenant-supplied input through it. |
| The whole `/api/admin/plugin-set` surface | admin API | See below. |

That last row is the tenancy statement worth spelling out. **The plugin set is
an operator mechanism and is never tenant-facing on shared Cloud.** A plugin
runs in-process with the kernel and holds its grants; the set of loadable code
has to be part of the artefact that gets reviewed, signed and rolled back
(SEC-G1). On a shared cluster there is no coherent meaning for "this tenant's
plugin" — it would be everyone's.

The tenant extension lane on hosted is the **declarative tier**.
[Cloud extensibility](../cloud-extensibility.md) has the full ladder and its
matrix; this page does not restate it.

## Scaling seams

Each of these is deferred, and each has an infrastructure signal that says when
deferring it stops being reasonable. They are listed in the order the signals
usually arrive.

| Seam | Trigger | What changes |
|---|---|---|
| **Dedicated worker pool per tenant** | One tenant's runs visibly delay others' despite queue caps | DP-T's design. Compute separates; the database does not. |
| **Schema-per-tenant** | Postgres contention that pool partitioning did not fix — connection slots, buffer cache, lock waits | RLS stops being the only boundary. A migration story per tenant appears, which is the real cost. |
| **Database-per-tenant** | A compliance ask, or one tenant large enough to size an instance around | Backup, restore and migration all become per-tenant operations. |
| **Regional residency** | A residency requirement in a contract | A cell per region, and tenant routing that knows where a tenant lives. |
| **Cell (cluster) sharding** | A cluster large enough that its blast radius is unacceptable | See below. |

The order matters: the first two are triggered by *your metrics*, the next two
by *someone else's contract*. Instrument for the first two.

## Data-plane cell layout

**v1 posture: one shared cluster per region.** One EKS or GKE cluster, one
managed Postgres, one Redis, one object store, all tenants pooled. This is what
`deploy/tofu/stacks/saas-reference/` builds, and it is the right starting shape
because it is the one the OSS chart already runs.

**Growth path: cells.** A cell is one complete data plane — cluster, database,
cache, bucket — holding a subset of tenants. Cells are the answer to blast
radius: a bad migration, a bad deploy or a cluster-level failure reaches one
cell's tenants rather than all of them. The control plane knows which cell a
tenant lives in; nothing in the data plane does, which is what keeps the chart
unforked.

**What moves a tenant between cells:**

| Reason | Notes |
|---|---|
| Size | A tenant whose load distorts a cell's capacity planning |
| Dedicated tier | Buying isolation may mean buying a cell, not just a pool |
| Residency | The only reason that is not negotiable |

A tenant move is a data migration — database rows, object-store prefixes, and
in-flight Temporal workflows that cannot be moved mid-run. **Nothing in this
repository implements it**, and the honest thing to say about cell sharding is
that the layout is easy and the migration is the whole problem.

## What this does not cover

- **Billing, entitlements, SSO, the admin console** — `ee/`, by design. The
  `check_compute_entitlements` seam that multitenancy-hardening shipped is where
  the data plane asks the control plane a question; what answers it is not
  designed here.
- **Tenant onboarding and lifecycle** — control plane.
- **The unit economics and the Code-node tier policy** — see the sections that
  follow, which are P9.2's deliverables.

## Related

[Running on Kubernetes](kubernetes.md) · [Infrastructure as code](terraform.md) ·
[What it costs](costs.md) · [Cloud extensibility](../cloud-extensibility.md)
