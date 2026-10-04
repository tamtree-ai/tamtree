# SaaS reference architecture

See how a hosted, multi-tenant Tamtree would be built on the standard Helm chart: how tenants share a cluster, what keeps them apart, what the hosted profile refuses, and what it costs per tenant.

!!! info "Before you start"
    For platform teams planning to host Tamtree for other organisations. Read [Running on Kubernetes](../choose-a-setup/kubernetes.md) and [What it costs](../size-and-cost/costs.md) first. About 20 minutes to read.

!!! warning "A design only: no supported product exists"
    This describes the infrastructure a hosted Tamtree **would** run on. There is no hosted Tamtree to buy, and nobody operates this. The companion stack, `deploy/tofu/stacks/saas-reference/`, is checked by CI but never applied.

    It covers infrastructure only. Billing, entitlements, organisation structure and the admin console belong to the control plane, behind the `ee/` boundary and not in this repository. They appear here only as the interfaces the data plane calls.

## The split

| | Control plane | Data plane |
|---|---|---|
| What it is | the `ee/` boundary | the open-source Helm chart, **unmodified** |
| Owns | billing, entitlements, organisations, admin console, tenant lifecycle | running tenants' work |
| Designed here | **no**, interfaces only | yes, as configuration |
| Source | not in this repository | `deploy/helm/tamtree` |

**The design must never need a fork of the chart.** Everything the hosted setup needs is either a setting the chart already has, or a change to the chart itself, never a private patch. A forked chart would let the open-source and hosted deployments drift apart, and the hosted one would stop testing the open-source one. Check any future change against this rule.

Everything this design adds is configuration: values the chart already accepts, such as `priorityClassName`, and resources the companion stack creates. Anything not yet possible is marked as such.

## Shared tenancy uses what already ships

By default, tenants are **pooled**: many tenants share one cluster, one database and one set of workers. That is only safe because the isolation sits in layers that already exist and are already tested.

| Mechanism | Where it lives | What it keeps apart |
|---|---|---|
| **Postgres row-level security on `workspace_id`** | the first migration, on every tenant table | Rows. A query that forgets a filter returns nothing, never another tenant's data. |
| **Runtime logins that do not own the database** | `tamtree_app`, `tamtree_engine`, `tamtree_threads` | Row-level security itself. Tamtree connects without `BYPASSRLS`, so it cannot get around the policy, and in production it refuses to start with a superuser login. |
| **Object store prefixes** | `ws/{workspace_id}/…` | Stored files. |
| **Run limits per workspace** | a concurrency limit in each worker | Fair shares. Work over the limit fails at once with a retryable `WorkspaceBusyError` and goes back on the queue. |
| **Rate limits per workspace** | `TAMTREE_CODE_RUN_RATE_PER_MIN`, `TAMTREE_CODE_GEN_RATE_PER_MIN` | The editor's code endpoints, which use CPU and model spend. |

All five are enforced in software; none separates hardware. Every pooled tenant shares a process, its memory, its CPU and its database connections, and the next sections deal with what that leaves open.

## What this design adds to the chart

### 1. Priority classes and KEDA limits

Pooled tenants share worker pools, so when the cluster is full, something must give way. Without priority classes, Kubernetes evicts whatever is convenient.

| Class | Value | Applied to | Why |
|---|---|---|---|
| `tamtree-system` | 1000 | `api`, `webhook`, system workers | The control path. If these lose, every tenant is down. |
| `tamtree-dedicated` | 500 | dedicated worker pools | A tenant paying for its own pool should not be evicted for a pooled one. |
| `tamtree-pooled` | 100 | shared worker pools | The layer that stretches. |

KEDA, which adds and removes worker pods as Temporal's queues grow and shrink, follows the same logic. Pooled worker pools never scale below a minimum, so there is always capacity to accept work. Dedicated pools, [once built](#dedicated-worker-pools-designed-not-built), would scale **to zero**, so an idle paying tenant would use no pod resources. Pod resources are not the same as money on this stack; see the warning under [Dedicated tenants](#dedicated-tenants).

### 2. Outgoing traffic rules for pods that run tenant work

The chart already ships a NetworkPolicy that denies traffic by default. The hosted setup narrows what may leave, with one correction that is easy to get wrong.

!!! warning "The `api` pod needs outgoing access too"
    It seems natural to allow outgoing traffic only from worker pods, since workers run tenant work. Here that is wrong. **Connectors defined by a tenant, with HTTP specs the workflow author writes, run inside the `api` pod**, so a tenant's connector sends its request from the API, not from a worker. A policy that forgets this breaks connectors with a timeout instead of a clear error.

`TAMTREE_EGRESS_BLOCK_PRIVATE` stays **on**. It stops a tenant's workflow from reaching the cluster's internal addresses: the metadata service, the database, another tenant's pod. On the hosted setup it is required, with no per-tenant exception.

### 3. Noisy neighbours, and what this does not solve

Queue limits cap how much work one tenant can have running. They do **not** cap the resources that work uses once it runs, and they cannot touch one shared resource at all.

**No worker-level control limits load on Postgres.** A tenant running expensive queries uses connection slots, buffer cache and disk I/O on a database every other tenant shares. Splitting worker pools separates compute and leaves the database exactly as shared as before. This is the signal for the first [scaling step](#scaling-steps) below, and the first thing to measure.

## What the hosted profile refuses

`TAMTREE_DEPLOYMENT_PROFILE=hosted` is built and enforced today. It is meant for an instance whose tenants do not trust each other.

| Refused on hosted | Why |
|---|---|
| Code steps, and Run Code in the editor, **in the shared worker or the API** | The worker's sandbox protects one workspace's code from itself, not tenants from each other. On hosted, code runs only on the workspace's own App Runtime; see [Code on hosted](#code-on-hosted-the-app-runtime). |
| Curated Media steps, which run ffmpeg | They run a binary the image does not include, on input the tenant supplies. |
| Knowledge-base preparation with custom code | Same reason as Code steps. |
| The whole `/api/admin/plugin-set` API and its screens | See below. |
| `*` as a chat widget's allowed site | Each widget must list the sites it runs on. |
| One shared App Runtime address for all workspaces | One address would be one pod for every tenant; Tamtree refuses to start with it. |
| AWS roles in Tamtree's own account | Such a role belongs to the operator; see [Cloud Functions setup](cloud-functions-setup.md#roles-in-tamtrees-own-account). |

The worker also needs the App Runtime's mTLS files to start: `TAMTREE_APP_RUNTIME_CA_FILE`, `TAMTREE_APP_RUNTIME_CERT_FILE` and `TAMTREE_APP_RUNTIME_KEY_FILE`.

**The plugin set is for operators only, never for tenants on a shared instance.** A plugin runs inside Tamtree's own process, with Tamtree's permissions. The set of code Tamtree loads must be part of the image that gets reviewed, signed and rolled back as a unit. On a shared cluster, "this tenant's plugin" would be everyone's plugin.

Tenants extend a hosted instance with **declarative extensions** instead. [What runs where](../../developer-guide/package/what-runs-where.md) sets out every kind of extension and where each may run.

## Code on hosted: the App Runtime

On the hosted profile, Code steps and Run Code run only on the workspace's own **App Runtime**: a pod for that one workspace, which Tamtree creates and keeps healthy. Tamtree sends code there only when both of these are true:

1. **The workspace's plan includes the App Runtime.** Tamtree asks the control plane through its entitlement check. Which plans include it is a control-plane decision, not part of this design.
2. **The pod meets the isolation minimum.** Its last report must show all of:
    - a kernel-isolating `runtimeClass` (`gvisor` or `runsc`);
    - a NetworkPolicy that denies traffic by default;
    - a seccomp profile;
    - a read-only root filesystem.

    Two more conditions are set when the pod is created, because the pod cannot be trusted to report them: a Kubernetes Secret scoped to that workspace, and no platform credentials.

A runtime that falls short of the minimum is not broken. On a cluster its operator runs for one tenant it may be exactly what was asked for, and it can be healthy while still refusing Code steps. A runtime scaled to zero counts as available; Tamtree wakes it when a step needs it.

??? note "An earlier version of this design"
    Before the App Runtime existed, this design allowed Code steps on hosted only for tenants with a dedicated worker pool, and warned that this bounded the damage from a sandbox escape to one tenant without being a security boundary. The App Runtime replaced that plan: each workspace's code now runs in its own gVisor-isolated pod, and access is decided per workspace by entitlement.

## Dedicated worker pools: designed, not built

A paid tier where a tenant gets its own worker pool and task queues has been designed: a `workspaces.queue_prefix` column, queues named `tq-ws-{prefix}-{base}`, pools the operator declares in `TAMTREE_DEDICATED_QUEUE_PREFIXES`, Tamtree routing work to pools it never creates, and tenant pools scaling to zero.

**None of it is built yet.** The design is described here because the tables below depend on it.

!!! warning "What a dedicated pool gives, and what it does not"
    A dedicated pool separates a workspace's **execution**: its runs use pods nobody else shares. It does **not** change what code can run. A dedicated pool runs the same image as the shared pool, with the same permissions.

    So a dedicated pool answers noisy neighbours and resource limits. It does not protect one tenant from another tenant who breaks out of a sandbox. Do not let a pricing page or a tier table suggest otherwise. Code isolation comes from the [App Runtime](#code-on-hosted-the-app-runtime).

The [architecture document](../../architecture.md) also describes a per-workflow form (`isolation: dedicated`, queues named `tq-flow-{id}`). Nothing in the code implements it; treat the per-workspace design above as the one to build.

## Scaling steps

Each of these is deferred, and each has a signal that says when to stop deferring it. They are listed in the order the signals usually arrive.

| Step | Signal | What changes |
|---|---|---|
| **A worker pool per tenant** | one tenant's runs visibly delay others' despite queue limits | the dedicated pool design above; compute separates, the database does not |
| **A schema per tenant** | Postgres contention that separate pools did not fix: connection slots, buffer cache, lock waits | row-level security stops being the only boundary; each tenant now needs its own migrations, which is the real cost |
| **A database per tenant** | a compliance requirement, or one tenant big enough to size a database around | backup, restore and migration all become per-tenant work |
| **Data kept in one region** | a contract that requires it | one cell per region, and routing that knows where each tenant lives |
| **Cells (several clusters)** | a cluster so large that one failure would affect too many tenants | see [Cells](#cells) |

The first two signals come from your own metrics; the next two come from someone else's contract. Measure for the first two.

## Cells

**To start: one shared cluster per region.** One EKS or GKE cluster, one managed Postgres, one Redis and one object store, with all tenants pooled. This is what `deploy/tofu/stacks/saas-reference/` builds, and it is the right starting point because it is what the open-source chart already runs.

**To grow: cells.** A cell is one complete data plane (cluster, database, cache and bucket) holding some of the tenants. Cells limit the damage of a bad migration, a bad deploy or a cluster failure to one cell's tenants. The control plane knows which cell each tenant lives in; nothing in the data plane does, which keeps the chart unforked.

Reasons to move a tenant to another cell:

| Reason | Notes |
|---|---|
| Size | the tenant's load distorts the cell's capacity planning |
| Dedicated tier | buying isolation may mean buying a whole cell, more than a pool |
| Data residency | the only reason that cannot be negotiated |

Moving a tenant is a data migration: database rows, object store prefixes, and Temporal workflows that cannot be moved while they run. **Nothing in this repository does it.** Setting up cells is the easy part; moving tenants between them is the hard one.

## Unit economics

The method is the same as [What it costs](../size-and-cost/costs.md): list prices with dates, and formulas you fill in. Compute prices were checked **2026-07-28**. The fixed cost per cluster is the verified EKS bill on that page, which leaves out storage, the load balancer and egress.

### Pooled tenants

```
cost_per_pooled_tenant = fixed_cluster_cost / tenant_count
                       + storage_growth_per_tenant
                       + marginal_compute        # ≈ 0 until the cluster saturates
```

Each extra pooled tenant costs almost nothing until the cluster runs out of room. That is the whole economic case for pooling:

| Tenants per cluster | Fixed cost each |
|---:|---:|
| 10 | **$28.84** |
| 50 | **$5.77** |
| 200 | **$1.44** |
| 1,000 | **$0.29** |

Storage changes this little. At 13.7 MB per 1,000 runs, a tenant doing 1,000 runs a month adds up to **0.16 GB a year**, and one doing 10,000 runs a month up to 1.61 GB (less in practice, since Temporal's share stops growing). A thousand tenants at 1,000 runs a month come to about 160 GB a year.

**What runs out first is not in this table.** [Sizing](../size-and-cost/sizing.md) measured one Docker host levelling off at about 150 users at once, and its organisation size is an estimate. How many tenants one cluster holds before it stops absorbing more has not been measured. Read these rows as the cluster's cost divided by tenants, not as a capacity figure.

### Dedicated tenants

```
cost_per_dedicated_tenant = nodes × 59.86           # m7g.large, verified 2026-07-28
                          + fixed_cluster_cost / tenant_count
                          + storage_growth_per_tenant
```

| Pool size | Compute alone |
|---|---:|
| 1 × `m7g.large` | **$59.86** |
| 2 × `m7g.large` | **$119.72** |
| 3 × `m7g.large` | **$179.58** |

**The lowest price at which the dedicated tier does not lose money:**

| The cluster has | Node cost | + share of fixed cost | **Minimum** |
|---|---:|---:|---:|
| 50 pooled tenants | $59.86 | $5.77 | **$65.63** |
| 200 pooled tenants | $59.86 | $1.44 | **$61.30** |

With 200 tenants, a dedicated tenant costs about **40 times** a pooled one, before any margin. That is a minimum cost, and the price must sit above it.

!!! warning "A pool that scales to zero still costs the node"
    In the dedicated pool design, idle pools scale to zero pods, and KEDA can do that. But **nothing in `aws-eks` scales nodes**: there is no Karpenter and no cluster autoscaler, and `node_max_size` only sets a ceiling.

    So on the stack as built, an idle dedicated pool frees its pod resources and **still pays $59.86 a month for the node**. Scaling to zero frees room for other work; it saves money only once something removes the node. Dedicated-tier pricing that assumes otherwise is wrong by the full node cost.

## What this does not cover

- **Billing, entitlements, single sign-on, the admin console:** these are in `ee/`. The data plane asks the control plane through the `check_compute_entitlements` interface; what answers it is not designed here.
- **Tenant sign-up and lifecycle:** the control plane.

## Related

- [Running on Kubernetes](../choose-a-setup/kubernetes.md)
- [Infrastructure as code](../choose-a-setup/infrastructure-as-code.md)
- [What it costs](../size-and-cost/costs.md)
- [What runs where](../../developer-guide/package/what-runs-where.md)
