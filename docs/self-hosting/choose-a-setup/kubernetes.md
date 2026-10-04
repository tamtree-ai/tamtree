# Running on Kubernetes

The Helm chart deploys the application tier as **one Deployment per role** — `api`, `webhook`, and
one per worker pool — all from a **single image**, with the role selected by the container command.

```sh
helm install tamtree deploy/helm/tamtree \
  -f deploy/helm/tamtree/values-medium.yaml \
  --set secrets.existingSecret=tamtree-prod-secrets
```

If you are running one server rather than a cluster, read
[Running on one server](one-server.md) instead. Compose is the better shape below the team
band, not the lesser one.

**If you do not have a cluster yet**, [Infrastructure as code](infrastructure-as-code.md) builds one — the
`aws-eks` and `gcp-gke` stacks provision the cluster, the managed database, cache and object store,
and install this chart on top with the values already wired together. This page is what you need
when the cluster is yours and only the chart is ours.

**And before you commit to this shape**, read [What it costs](../size-and-cost/costs.md): the verified EKS floor is
**≈$285/month** against **≈€13** for a single server carrying the same team band, and the control
plane plus one NAT gateway cost more than the compute running the application. Kubernetes earns
that when you need more workers than one machine holds, or when one host being a single point of
failure is unacceptable — not before.

## Choosing a preset

| Preset | Band | Concurrent runs | Bundled infra | Posture |
|---|---|---|---|---|
| `values-small.yaml` | hobby | ~10 | **on** | 1 replica/role, no PDB |
| `values-medium.yaml` | team | ~50 | **off** | 2 replicas, PDB + zone spread |
| `values-large.yaml` | org | ~250 | **off** | 3–4 replicas, + NetworkPolicy |

Pass exactly one with `-f`; each is a complete overlay for the roles it names.

**`small` needs the team band's hardware** (~4 vCPU / 8 GB), not the hobby band's. The 2 vCPU /
4 GB row in [Sizing](../size-and-cost/sizing.md) was measured against Docker Compose, which carries no kubelet, no
CNI and no control plane competing for the same box.

**`large`'s numbers are extrapolated, not measured.** The largest workload ever measured saturated
at ~150 concurrent users on a single host. Treat it as a starting configuration to load-test
against, not a capacity plan.

`medium` is the default recommendation for a team install. It is the first preset that is honestly
production-shaped: external Postgres, Redis, Temporal and object storage, two replicas of each HTTP
role behind PodDisruptionBudgets, and zone-level topology spread.

## What you must supply for `medium` and `large`

Both turn bundled infra **off**, so the install needs real backing services:

```sh
--set externalDatabase.url=...          # owner/admin, for migrations
--set externalDatabase.runtimeUrl=...   # tamtree_app   (api, webhook)
--set externalDatabase.engineUrl=...    # tamtree_engine (workers)
--set externalDatabase.threadsUrl=...   # tamtree_threads (ai-worker thread store)
--set externalRedis.url=...
--set config.temporal.address=temporal-frontend.temporal.svc:7233
--set config.objectStore.bucket=...
--set secrets.existingSecret=tamtree-prod-secrets
```

The three runtime URLs are **not** optional convenience. SEC-C1 requires the application to connect
as non-owner `NOBYPASSRLS` roles so Row-Level Security enforces tenant isolation; the production
boot **refuses** a superuser runtime role. The chart's `provision-roles` Job mints those logins
after migrations run, or you can pre-create them `WITH LOGIN`.

## Bundled infrastructure, and why it is hand-rolled

Postgres, Redis, Temporal and MinIO ship as first-class templates in this chart rather than as
upstream sub-chart dependencies. That is a deliberate decision (D-DI15, reviewed and **retracted**
2026-07-28), not an unfinished migration.

The plan had been to depend on the Bitnami sub-charts while overriding every image to a maintained
upstream one. That turned out not to be possible:

- The Bitnami charts now default to **unpinned `bitnami/*:latest`** (the free catalog collapsed to a
  moving tag in August 2025; versioned images moved to `bitnamilegacy`, frozen and unpatched).
  Adopting them as-is reintroduces exactly the unpinned-image problem the rest of this work closed.
- The override escape hatch does not work, because the charts are contracts against the **Bitnami
  filesystem layout**, not against the upstream software. The redis chart launches
  `/opt/bitnami/scripts/start-scripts/start-master.sh`, mounts three `/opt/bitnami/redis/*` paths,
  loads modules from a fourth and hardcodes uid 1001. Point the image at `library/redis` and none of
  those paths exist.

So the chart keeps ~200 lines it owns, pinned to maintained upstream images, and lints and templates
**offline** — no `helm dependency build`, no `Chart.lock`, no third-party catalog policy in the
supply chain. What is given up is the sub-charts' HA features (Postgres replication, Redis
Sentinel), which matters less than it sounds: `medium` and `large` push you to managed Postgres and
Redis, where HA is the provider's problem, and the bundled infra exists for demos and the kind
smoke.

The full evidence, with reproduction commands, is in
[Deployment review §8](../../contributing/ship-it/deployment-review.md).

!!! warning "Bundled infra is demo posture"
    Single replica, one PVC each, and a Temporal `auto-setup` container. It is there so a first
    install works with nothing external — not because it is durable. Take backups
    ([Backup and restore](../keep-it-running/backup-restore.md)) and move to managed services before you depend on it.

### Bundled MinIO credentials

There is no default password any more. Leave `minio.auth.rootPassword` empty and the chart
generates one into the release Secret, stable across upgrades. It doubles as the S3 secret key the
application uses:

```sh
kubectl get secret <release>-tamtree-secret \
  -o jsonpath='{.data.AWS_SECRET_ACCESS_KEY}' | base64 -d
```

## Upgrades

The role image is one artifact, so an upgrade is one tag change:

```sh
helm upgrade tamtree deploy/helm/tamtree -f values-medium.yaml \
  --set image.tag=0.2.0 \
  --atomic --timeout 10m
```

`--atomic` rolls the release back automatically if it does not go Ready inside the timeout. Use it.
A half-applied upgrade is the worst state to debug from.

**Ordering is handled by the chart, not by you.** Migrations run as a `pre-install`/`pre-upgrade`
hook Job, never at application boot, and `provision-roles` runs after `migrate` and before any
application process — in every shape, every runbook and every restore path. That ordering is a hard
invariant: the production boot refuses a superuser runtime role, so an app pod that starts before
`provision-roles` has run will not start at all.

**Rollback is the previous image tag** (D-DI14):

```sh
helm rollback tamtree            # previous release
# or explicitly
helm upgrade tamtree deploy/helm/tamtree -f values-medium.yaml --set image.tag=0.1.0 --atomic
```

!!! danger "Rolling back the image does not roll back the database"
    Migrations are forward-only. `helm rollback` returns the *pods* to the previous tag against a
    database that is still on the newer schema. That is safe only when the newer schema is
    backward-compatible with the older code — which is the design intent, but verify it for the
    specific version pair before relying on it in an incident. If it is not, restore from backup
    ([Backup and restore](../keep-it-running/backup-restore.md)) rather than rolling the image back.

### Plugin rollouts

Third-party plugins are **boot-only** (SEC-G1): a plugin must be baked into the image *and* named in
the allowlist. There is no runtime install path and no writable production plugin directory, so a
plugin change is an image change:

```sh
tamtree plugin export-requirements --out deploy/docker/third-party-plugins.txt
# your CI builds and pushes an image from that file
helm upgrade tamtree deploy/helm/tamtree -f values-medium.yaml \
  --set image.tag=<new> --set plugins.setHash=<hash>
```

`plugins.setHash` is rendered as the `tamtree.dev/plugin-set-hash` pod annotation on every Tamtree
Deployment, so step three changes the pod template and Kubernetes drains and replaces each
Deployment with its own rolling update. Temporal makes that invisible to in-flight runs. Nothing in
the chart watches or reconciles — Tamtree deliberately ships no plugin controller.

Verify convergence with `tamtree plugin rollout --wait`.

!!! note "The `webhook` role is blind to this check"
    `webhook` writes no `plugin_set_boot_reports` row, so `rollout --wait` can report converged
    while a stale webhook pod still runs old plugin code. The worker half of this gap was closed by
    migration `0057`; the webhook half is open and
    [referred](../../contributing/ship-it/deployment-review.md). Restart the webhook Deployment explicitly if a plugin change
    affects it.

## Production posture

All three toggles default **off** and are turned on by the presets:

- **`podDisruptionBudget.enabled`** — one PDB per *multi-replica* Deployment. Single-replica
  Deployments are skipped deliberately: `maxUnavailable: 1` on one replica permits the eviction it
  was meant to prevent, and `minAvailable: 1` there can never be satisfied and blocks node drains
  forever. Run two replicas of anything you want protected. Worker pools under KEDA have no static
  replica count, so their budgets follow `keda.minReplicas`.
- **`topologySpread.enabled`** — zone-level spread, `ScheduleAnyway`. Do not change that to
  `DoNotSchedule` on a single-zone or single-node cluster: pods will sit Pending rather than merely
  unbalanced.
- **`networkPolicy.enabled`** — default-deny plus narrow allowances. See below.

### NetworkPolicy

The policy set is short because the architecture is: there is **no east-west HTTP** between Tamtree
services. They coordinate through Postgres, Redis and Temporal, never by calling each other, so no
rule permits one Tamtree pod to reach another.

Two things to configure before enabling it:

```sh
--set networkPolicy.ingressControllerNamespace=ingress-nginx
--set networkPolicy.monitoringNamespace=monitoring
# and, with bundled infra off, the addresses of your managed services:
--set networkPolicy.externalInfra[0].cidr=10.20.0.0/16
```

With bundled infra off and `externalInfra` empty, default-deny egress blocks the application from
reaching its own database.

The `api` pod is granted internet egress by default. That is not an oversight: declarative-extension
spec probes and `load_options` execute author-supplied HTTP specs **in the API process** on user
request, behind `SafeHttpClient` and the private-range egress block. Set
`networkPolicy.apiInternetEgress=false` if you use neither feature — a probe will then hang until it
times out rather than fail cleanly.

### Client addresses and access logs

The `api` and `webhook` pods believe `X-Forwarded-For` from `config.forwardedAllowIps` (default
`"*"`), so per-address limits (the login throttle and the resume route) see the caller rather than
the ingress controller. `"*"` is right only while the NetworkPolicy admits nothing but the
controller. With the policy off, set it to the controller's pod CIDR.

Resume URLs (`/webhook/resume/…`) and test-capture URLs (`/webhook/test/…`) carry a bearer token in
the path. Tamtree redacts it from its own access log, but the ingress controller's log is yours to
configure. For ingress-nginx, use a `log-format-upstream` that logs `$uri` without those segments,
or drop the path for `/webhook/`.

!!! warning "Your CNI decides whether any of this is enforced"
    Kubernetes NetworkPolicy is enforced only if the CNI implements it. Calico, Cilium and Antrea
    do; kind's default kindnet and several managed defaults do not. On a CNI that ignores policy the
    objects still render and still appear in `kubectl get networkpolicy` — you get the paperwork of
    a network boundary and none of the enforcement. Confirm before relying on it.

### Ephemeral disk

Under `readOnlyRootFilesystem` only `/tmp` and `/var/tamtree/sandbox` are writable, and both are
emptyDirs on the node's ephemeral storage. `/tmp` carries the code-package cache at up to
`config.codePackages.setMaxMb` (250 MB) **per package set**, so it is a real ceiling. Both are
sized (`ephemeral.tmpSizeLimit`, `ephemeral.sandboxSizeLimit`): unsized, one pod filling the node's
disk evicts every pod on it; with a limit the kubelet evicts only the pod that crossed its own.

## Setting something the chart does not have a value for

`config:` enumerates the settings this chart knows about, and that list can never be complete —
settings land in the application faster than deploy artifacts learn about them. Rather than pretend
otherwise, two passthroughs reach every Tamtree role:

```yaml
extraEnv:
  - name: OTEL_EXPORTER_OTLP_TRACES_ENDPOINT
    value: http://otel-collector.observability.svc:4318

extraEnvFrom:
  - secretRef:
      name: tamtree-otel-headers
```

Precedence, highest first: `extraEnv` → `extraEnvFrom` → the chart's Secret → the chart's ConfigMap.
An escape hatch that lost to the thing it is escaping would not be one.

!!! warning "Credentials go in `extraEnvFrom`, never `extraEnv`"
    `extraEnv` values are literals: they end up in your `values.yaml`, in your git history, in the
    release, and in `helm get values`. `OTEL_EXPORTER_OTLP_HEADERS` is the obvious trap — it carries
    an auth token. Put it in a Secret and reference it with `extraEnvFrom`.

### Values validation

`values.schema.json` is checked on every `helm install`, `upgrade`, `template` and `lint`, and the
**root object is closed**: an unrecognised top-level key fails the install rather than being
ignored. That is a deliberate trade. Charts usually leave the root open so unknown keys forward to
sub-charts — this one has no sub-charts (see above), so an unrecognised top-level key is always a
typo, and a typo'd setting that silently never applies is the worst kind of configuration bug.

One level down, `config`, the worker pools and the bundled-infra blocks stay open, so adding a
setting stays a one-file change.

## Autoscaling

KEDA scales each worker pool on its queues' Temporal backlog, one `ScaledObject` per pool. It must
be installed cluster-wide — the chart does not bundle it. With `keda.enabled=false` the pools run at
their static `replicas` and no `ScaledObject` is rendered.

Only the `tamtree-system` batch pool may scale to zero. The latency-sensitive pools keep a warm
replica: a run that waits for a pod to schedule has already blown any interactive latency budget.

Nothing scales `api` or `webhook` — they are a fixed replica pair per preset.

## Monitoring

`metrics.serviceMonitor.enabled` and `metrics.prometheusRule.enabled` integrate with
kube-prometheus-stack. Both are additionally gated on the Prometheus Operator CRDs existing, so
leaving them on cannot break an install on a cluster with no operator. Full guide:
[Monitoring](../keep-it-running/monitoring.md).

The workers serve `/metrics` only when `config.metricsPort` is non-zero — a worker has no HTTP
server of its own — so the worker `PodMonitor` renders only when you set it. `prometheus_client`
registries are per process, so the api's `/metrics` carries only the api's counters.

## Known limitations

- **JavaScript Code nodes do not run.** The sandbox applies `RLIMIT_NPROC = 64` (SEC-D1), below what
  Deno needs to create its worker threads, so a JS Code node fails at startup on **any Linux host** —
  Compose included, not just Kubernetes. Python Code nodes are unaffected.
  ([Deployment review §26](../../contributing/ship-it/deployment-review.md).)
- **A worker gives no readiness signal.** It logs nothing at startup and the chart renders no
  probes for it, so Kubernetes marks a worker pod Ready before it has registered as a Temporal
  poller. During a rolling update a `minReplicas: 1` pool can briefly have no poller on its queues.
  Setting `config.metricsPort` gives the worker an HTTP server and makes a probe possible — a
  workaround, not a fix. ([Deployment review §27](../../contributing/ship-it/deployment-review.md).)
- **`tamtree compile` does not work inside the production image.** Correct by design — import-linter
  keeps services off the authoring SDK — but the verb is still offered where it always fails.
- **Qdrant is unreachable from the production image.** The adapter is a dev-only plugin; to use it,
  declare it in your plugin set and rebuild.
