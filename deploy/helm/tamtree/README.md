# Tamtree Helm chart

Six Deployments from one image: `api`, `webhook`, and one per worker pool. Roles are
selected by command, not by image (`§18.2`), so every pod runs the same tag and a rollout
is a single `image.tag` change.

```sh
helm install tamtree deploy/helm/tamtree -f deploy/helm/tamtree/values-medium.yaml
```

Full operator guide — upgrades, rollback, plugin rollouts, network posture:
[docs/self-hosting/choose-a-setup/kubernetes.md](../../../docs/self-hosting/choose-a-setup/kubernetes.md).

## Sizing presets

Three preset files map the measured bands in [`docs/self-hosting/size-and-cost/sizing.md`](../../../docs/self-hosting/size-and-cost/sizing.md)
onto chart values. Each is a **complete overlay** for the roles it names — pass exactly one
with `-f`, on top of the chart's defaults.

| Preset | Band | Concurrent runs | Bundled infra | Posture |
|---|---|---|---|---|
| `values-small.yaml` | hobby | ~10 | **on** | 1 replica/role, no PDB |
| `values-medium.yaml` | team | ~50 | **off** | 2 replicas, PDB + zone spread |
| `values-large.yaml` | org | ~250 | **off** | 3-4 replicas, + NetworkPolicy |

**small** runs everything in-cluster including Postgres, Redis, Temporal and MinIO, so a
new install works with no external dependencies. It is a demo posture wearing a production
label: single-replica infra on one PVC each, and one replica of every application role, so
any voluntary eviction is a brief outage. Note that it needs the *team* band's hardware
(~4 vCPU / 8 GB), not the hobby band's — the 2 vCPU / 4 GB row in `sizing.md` was measured
against Docker Compose, which carries no kubelet, CNI or control plane. At 4 GB, run
[single-server.md](../../../docs/self-hosting/choose-a-setup/one-server.md) instead; Compose is the better shape
at that size rather than the lesser one.

**medium** is the first preset that is honestly production-shaped. Bundled infra is off and
you supply managed Postgres, Redis, Temporal and object storage; both HTTP roles run two
replicas behind PodDisruptionBudgets, so a node drain rolls rather than interrupts, and
zone-level topology spread keeps a zone loss from taking every replica. This is the default
recommendation for a team install.

**large** scales medium's shape to the org band and turns NetworkPolicy on. Its numbers are
**extrapolated, not measured** — the largest workload ever measured was 200 concurrent users
against a single Docker host, which saturated at ~150. Use it as a starting configuration to
load-test against, not as a capacity plan.

Every preset assumes `keda.enabled=true`. With KEDA off, the static `replicas` in each pool
applies and the `keda:` blocks are inert.

## Where the resource numbers come from

The default requests and limits are anchored to a measured per-service idle RSS from the
six-container `scale` overlay, not to estimates:

| Role | Measured idle | Default request |
|---|---|---|
| `api` | 264 MiB | 384 Mi |
| `webhook` | 263 MiB | 320 Mi |
| worker (runs) | 262 MiB | 512 Mi |
| worker (system) | 269 MiB | 512 Mi |

The rule is **request ≥ measured idle, with margin**: a pod idling above its own request is
a first-choice eviction candidate exactly when the node is under pressure. Limits carry the
load headroom. Per-service behaviour *under load* is still unmeasured — see
`docs/self-hosting/size-and-cost/sizing.md` § "What is not measured".

## Disruption budgets

`podDisruptionBudget.enabled` renders one PDB per **multi-replica** Deployment. Single-replica
Deployments are skipped deliberately: `maxUnavailable: 1` on one replica permits the eviction it
was meant to prevent, and `minAvailable: 1` there can never be satisfied, so it blocks node drains
forever. A budget you cannot drain past is worse than no budget. Run two replicas of anything you
want protected. Worker pools under KEDA have no static replica count, so their budgets follow
`keda.minReplicas` — the floor KEDA guarantees.

A PDB covers *voluntary* disruption only: node drains, cluster upgrades, autoscaler scale-down. A
node failing is not negotiable and no budget changes that.

## Ephemeral disk

Under `readOnlyRootFilesystem` only `/tmp` and `/var/tamtree/sandbox` are writable, and both are
emptyDirs drawing on the node's ephemeral storage. `/tmp` carries the code-package cache
(`config.codePackages.cacheDir`) at up to `setMaxMb` (250 MB) **per package set**, plus every
per-invocation sandbox workdir — so it is a real ceiling, not a theoretical one. `ephemeral.tmpSizeLimit`
bounds it. Unsized, one pod filling the node's disk evicts every pod on that node; with a limit the
kubelet evicts only the pod that crossed its own. Raise it if your flows import many distinct
package sets, and check the node has the ephemeral storage to back it.

## Pod UID

Pods run as **uid/gid 999** — the `tamtree` user the image creates. If you build your own image
with a different uid, override `podSecurityContext`. (This said 1000 until P5.2, which is a uid the
image has no passwd entry for. Reads worked, so most things did; anything resolving a home
directory did not.)

## JavaScript Code nodes do not run on Kubernetes

Known limitation, and not a chart one. The sandbox applies `RLIMIT_NPROC = 64` (SEC-D1), which is
below what Deno needs to create its worker threads, so a JavaScript Code node fails at startup on
**any Linux host** — Compose included. Python Code nodes are unaffected. Tracked as §26 of
[deployment-review.md](../../../docs/contributing/ship-it/deployment-review.md); the fix belongs to the sandbox
owners, since the limit is a security control.

## NetworkPolicy and your CNI

`networkPolicy.enabled` renders a default-deny policy plus the narrow allowances the
architecture's "no east-west HTTP" invariant permits. **Kubernetes NetworkPolicy is only
enforced if your CNI implements it.** Calico, Cilium and Antrea do; the kind default
(kindnet) and several managed defaults do not. On a CNI that ignores policy the objects
still render and still appear in `kubectl get networkpolicy` — you get the paperwork of a
network boundary with none of the enforcement. Confirm enforcement before relying on it.

## Monitoring

`metrics.serviceMonitor.enabled` and `metrics.prometheusRule.enabled` integrate with
kube-prometheus-stack. Both are additionally gated on the Prometheus Operator CRDs existing,
so leaving them on cannot break an install on a cluster with no operator. See
[docs/self-hosting/keep-it-running/monitoring.md](../../../docs/self-hosting/keep-it-running/monitoring.md).

Alert rules under `files/alerts/` are a **mirror** of `deploy/monitoring/alerts/` — Helm
cannot read outside its own directory. `make monitoring-sync` refreshes the copy;
`make monitoring-sync-check` fails the build on drift.
