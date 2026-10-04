# `saas-reference`

> **Reference architecture — not a supported product. Validate-only; never applied by CI.**

The hosted posture from [docs/self-hosting/advanced/saas-reference.md](../../../../docs/self-hosting/advanced/saas-reference.md),
expressed as the parts of it that are infrastructure. **Nobody has ever applied
this stack.** It exists to be read alongside that document and checked by `tofu
validate`, so the design's claims are at least expressible as HCL.

## It extends `aws-eks`; it does not copy it

```hcl
module "base" {
  source = "../aws-eks"
  ...
}
```

The cluster, VPC, RDS, ElastiCache, S3, ingress, KEDA and the application
release all come from the base stack. Everything in `main.tf` is the tenancy
delta and nothing else. If the two ever disagree the base stack wins, which is
the whole reason for consuming it rather than forking it — and it is the
infrastructure counterpart of the design document's central rule, that the
hosted posture must not fork the Helm chart.

Two extension points were added to `aws-eks` so this would work rather than
requiring a copy: `extra_node_groups`, and outputs for the cluster endpoint and
CA bundle so this stack can point its own Kubernetes provider at the cluster the
base one builds.

## What it adds

| | |
|---|---|
| **Tiered node groups** | `pooled` and `dedicated`, both tainted `tamtree.io/tier` so nothing lands on them by accident, with matching tolerations in the chart values |
| **PriorityClasses** | `system` (1000) > `dedicated` (500) > `pooled` (100) — who loses when the cluster is full |
| **Egress posture** | The chart's default-deny plus `TAMTREE_EGRESS_BLOCK_PRIVATE`, including the `api` pod |
| **Hosted profile** | `TAMTREE_DEPLOYMENT_PROFILE=hosted`, `TAMTREE_ALLOW_WORKSPACE_CREATE=false` |
| **Enterprise data posture** | Bucket versioning, Multi-AZ RDS, HA NAT, 30-day backups — each a base default overridden upward |

The chart gained `priorityClassName` in P9.3 for exactly this reason. It was the
one thing the hosted posture needed that the chart could not express, and adding
it upstream is what kept the "no fork" rule true.

## Read this before believing the tier names

**A dedicated node group is a noisy-neighbour answer, not a security one.** It
gives a tenant pods nobody else shares. It does **not** change what code can
run: the same image, the same grants, the same sandbox as the pooled pool. The
design document states this at length and the tier table there carries it as a
footnote; it is repeated here because a file full of `dedicated` labels is
exactly where the misreading happens.

**The dedicated tier has no routing.** These nodes are capacity with nothing
addressed to them until **DP-T**
(`changes/2026-07-26-tenant-scoped-pools/`) ships the queue-prefix mechanism
that sends one tenant's runs to one pool. As of 2026-07-29 that subproject is
planned and unstarted.

**Scale-to-zero does not mean the bill goes to zero.** KEDA scales pods;
nothing here scales nodes. An idle dedicated pool releases pod resources and
keeps paying for `dedicated_min_size` nodes — $59.86/month each on 2026-07-28
prices. [costs.md](../../../../docs/self-hosting/size-and-cost/costs.md) prices the tier properly.

## Why CI can never apply this

The accept criterion is that no CI path can apply this stack, and it holds for
two independent reasons:

1. **The job only ever runs `validate`.** The `tofu-validate` matrix in
   `.github/workflows/ci.yml` runs `fmt -check`, `init -backend=false`,
   `validate` and `tflint`. There is no `apply` step in any workflow.
2. **There is no backend, and its absence is deliberate.** `versions.tf`
   declares no `backend` block, so there is no state for CI to read or write and
   nothing an apply could act on. That makes the guarantee structural rather
   than a matter of nobody adding a step. If you ever genuinely apply this,
   supply a backend with `-backend-config` at init time rather than committing
   one here.

CI also holds **no cloud credentials, ever** (the P6 invariant), so even an
`apply` step would have nothing to authenticate with.

## Verified, and not

`tofu fmt`, `tofu validate` and `tflint` are clean, and the stack is in the CI
matrix.

Beyond that: **nothing.** No `plan` has run against a live API — this repository
has no AWS account. And unlike the base stack, this one has a second layer of
unproven: it composes a stack that has itself never been applied. Treat it as a
readable design artefact, not as something to run.
