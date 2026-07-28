# Tamtree Helm chart

Six Deployments from one image: `api`, `webhook`, and one per worker pool. Roles are
selected by command, not by image (`§18.2`), so every pod runs the same tag and a rollout
is a single `image.tag` change.

```sh
helm install tamtree deploy/helm/tamtree -f deploy/helm/tamtree/values-medium.yaml
```

## Sizing presets

Three preset files map the measured bands in [`docs/ops/sizing.md`](../../../docs/ops/sizing.md)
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
[single-server.md](../../../docs/ops/single-server.md) instead; Compose is the better shape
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
`docs/ops/sizing.md` § "What is not measured".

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
[docs/ops/monitoring.md](../../../docs/ops/monitoring.md).

Alert rules under `files/alerts/` are a **mirror** of `deploy/monitoring/alerts/` — Helm
cannot read outside its own directory. `make monitoring-sync` refreshes the copy;
`make monitoring-sync-check` fails the build on drift.
