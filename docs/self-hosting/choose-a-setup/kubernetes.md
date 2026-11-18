# Running on Kubernetes

Install Tamtree on a Kubernetes cluster you already run, with the Helm chart: pick a size, connect managed services, and upgrade, roll back and scale safely.

!!! info "Before you start"
    For operators with a Kubernetes cluster and Helm. Running one server instead? [Running on one server](one-server.md) is the better setup below a team's size, not the lesser one. Takes about an hour.

## What it is

The Helm chart runs Tamtree's application as one Deployment per role (`api`, `webhook`, and one per worker pool), all from a single image, with the container command picking the role.

```sh
helm install tamtree deploy/helm/tamtree \
  -f deploy/helm/tamtree/values-medium.yaml \
  --set secrets.existingSecret=tamtree-prod-secrets
```

```mermaid
flowchart LR
    I["Ingress"] --> A["api ×2"]
    I --> W["webhook ×2"]
    A --> P[("Managed Postgres")]
    A --> R[("Managed Redis")]
    A --> T["Temporal"]
    T --> WR["worker pools<br/>scaled by KEDA"]
    WR --> P
    WR --> S[("Object storage")]
```

No cluster yet? [Infrastructure as code](infrastructure-as-code.md) builds one: the `aws-eks` and `gcp-gke` stacks create the cluster, the managed database, cache and object storage, and install this chart on top, already connected. This page is for when the cluster is yours and only the chart is Tamtree's.

Before you choose Kubernetes, read [What it costs](../size-and-cost/costs.md). The checked minimum on EKS is about $288 a month, against about €13 for one server carrying the same team load, and the control plane plus one NAT gateway ($105.85) cost almost as much as the two machines running Tamtree ($119.72). Kubernetes is worth that when you need more workers than one machine holds, or when one machine being a single point of failure is unacceptable.

## Choose a size

| Preset | Size | Runs at once | Bundled services | Setup |
|---|---|---|---|---|
| `values-small.yaml` | hobby | about 10 | on | 1 replica per role, no PDB |
| `values-medium.yaml` | team | about 50 | off | 2 replicas, PDBs and spread across zones |
| `values-large.yaml` | organisation | about 250 | off | 3 to 4 replicas, plus NetworkPolicy |

Pass exactly one with `-f`; each is a complete overlay for the roles it names.

`small` needs the team size's hardware (about 4 vCPU and 8 GB), not the hobby size's. The 2 vCPU / 4 GB row in [Sizing](../size-and-cost/sizing.md) was measured on Docker Compose, which has no kubelet, CNI or control plane competing for the same machine.

`large`'s numbers are estimated, not measured. The largest workload ever measured reached its limit at about 150 users at once on one machine. Treat `large` as a starting point to load-test, not a capacity plan.

`medium` is the recommended choice for a team. It is the first preset set up for real production: external Postgres, Redis, Temporal and object storage, two replicas of each HTTP role protected by PodDisruptionBudgets, and pods spread across zones.

## What `medium` and `large` need from you

Both turn the bundled services off, so you supply real ones:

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

The three runtime addresses are required. The application must connect as roles that do not own the database and cannot bypass row-level security, so that one workspace can never read another's rows. In production, Tamtree refuses to start with a superuser runtime role. The chart's `provision-roles` Job creates those logins after migrations run, or you can create them yourself `WITH LOGIN`.

## The bundled services, and why the chart writes its own

Postgres, Redis, Temporal and MinIO are templates in this chart, not dependencies on other charts. That was decided on 2026-07-28, after the plan to use other charts was reviewed and dropped.

The plan had been to depend on the Bitnami charts and override every image with a maintained upstream one. That turned out to be impossible:

- The Bitnami charts now default to unpinned `bitnami/*:latest` images. The free catalogue collapsed to a moving tag in August 2025, and versioned images moved to `bitnamilegacy`, frozen and no longer patched. Using them as they are brings back the unpinned-image problem the rest of this work removed.
- Overriding the image does not work either, because the charts depend on the Bitnami file layout, not on the software itself. The Redis chart runs `/opt/bitnami/scripts/start-scripts/start-master.sh`, mounts three `/opt/bitnami/redis/*` paths, loads modules from a fourth, and hard-codes user id 1001. Point it at `library/redis` and none of those paths exist.

So the chart keeps about 200 lines of its own, pinned to maintained upstream images, and lints and renders offline: no `helm dependency build`, no `Chart.lock`, and no third-party catalogue policy in the supply chain. What you give up is the other charts' high-availability features (Postgres replication, Redis Sentinel). That matters less than it sounds: `medium` and `large` move you to managed Postgres and Redis, where high availability is the provider's job, and the bundled services exist for demos and quick tests.

The full evidence, with commands to reproduce it, is finding 8 in [Deployment review](../../contributing/ship-it/deployment-review.md).

!!! warning "The bundled services are for demos"
    One replica each, one volume each, and a Temporal `auto-setup` container. They exist so a first install works with nothing outside the cluster, not because they are durable. Take backups ([Backup and restore](../keep-it-running/backup-restore.md)) and move to managed services before you depend on Tamtree.

### The bundled MinIO's password

There is no default password. Leave `minio.auth.rootPassword` empty and the chart generates one into the release's Secret, unchanged across upgrades. The application also uses it as its S3 secret key:

```sh
kubectl get secret <release>-tamtree-secret \
  -o jsonpath='{.data.AWS_SECRET_ACCESS_KEY}' | base64 -d
```

## Upgrade

Every role runs one image, so an upgrade is one tag change:

```sh
helm upgrade tamtree deploy/helm/tamtree -f values-medium.yaml \
  --set image.tag=0.2.0 \
  --atomic --timeout 10m
```

`--atomic` rolls the release back on its own if it is not Ready within the timeout. Use it: a half-applied upgrade is the hardest state to debug.

The chart handles the order for you. Migrations run as a `pre-install`/`pre-upgrade` hook Job, never when the application starts, and `provision-roles` runs after `migrate` and before any application process, in every setup, runbook and restore path. That order cannot change: in production, Tamtree refuses to start with a superuser runtime role, so an app pod that started before `provision-roles` ran would not start at all.

To roll back, go to the previous image tag:

```sh
helm rollback tamtree            # previous release
# or explicitly
helm upgrade tamtree deploy/helm/tamtree -f values-medium.yaml --set image.tag=0.1.0 --atomic
```

!!! danger "Rolling back the image does not roll back the database"
    Migrations only go forward. On an upgrade they run before the new pods start, and each release's migrations are written to work with the release before it, so `helm rollback` to the previous release runs its code against the newer schema safely. Rolling back further than one release is not covered by that rule: check the versions involved, or restore from backup ([Backup and restore](../keep-it-running/backup-restore.md)) instead of rolling back the image.

### Plugin changes

Third-party plugins only load when Tamtree starts: a plugin must be built into the image and named in the allowlist. There is no way to install one while Tamtree runs, and no writable plugin folder in production, so a plugin change is an image change:

```sh
tamtree plugin export-requirements --out deploy/docker/third-party-plugins.txt
# your CI builds and pushes an image from that file
helm upgrade tamtree deploy/helm/tamtree -f values-medium.yaml \
  --set image.tag=<new> --set plugins.setHash=<hash>
```

`plugins.setHash` becomes the `tamtree.dev/plugin-set-hash` annotation on every Tamtree Deployment's pods, so the third step changes the pod template, and Kubernetes replaces each Deployment's pods with its own rolling update. Temporal keeps runs in progress unaffected. Nothing in the chart watches or reconciles; Tamtree has no plugin controller, on purpose.

Check every component updated with `tamtree plugin rollout --wait`.

!!! note "The `webhook` role is not covered by this check"
    `webhook` writes no `plugin_set_boot_reports` row, so `rollout --wait` can report everything updated while an old webhook pod still runs old plugin code. Migration `0057` closed the worker half of this gap; the webhook half is still open (see [Deployment review](../../contributing/ship-it/deployment-review.md)). Restart the webhook Deployment yourself if a plugin change affects it.

## Production settings

All three are off by default, and the presets turn them on:

- `podDisruptionBudget.enabled`: one PDB per Deployment with more than one replica. Single-replica Deployments are skipped on purpose: `maxUnavailable: 1` on one replica allows exactly the eviction it should prevent, and `minAvailable: 1` there can never be met and blocks node drains for ever. Run two replicas of anything you want protected. Worker pools under KEDA have no fixed replica count, so their budgets follow `keda.minReplicas`.
- `topologySpread.enabled`: spreads pods across zones, with `ScheduleAnyway`. Do not change that to `DoNotSchedule` on a cluster with one zone or one node, or pods stay Pending instead of just being unevenly placed.
- `networkPolicy.enabled`: blocks all traffic by default and allows only what is needed. See below.

### A separate webhook address (recommended)

Set `ingress.webhookHost` (for example `hooks.example.com`) and `config.webhookPublicUrl` to `https://hooks.example.com`. Webhooks are then routed only on that host, never on the studio's, so a webhook reply written by a flow author never shares the studio's address. The TLS secret must cover both names.

### NetworkPolicy

The rules are short because Tamtree's services never call each other over HTTP. They coordinate through Postgres, Redis and Temporal, so no rule lets one Tamtree pod reach another.

Set two things before turning it on:

```sh
--set networkPolicy.ingressControllerNamespace=ingress-nginx
--set networkPolicy.monitoringNamespace=monitoring
# and, with bundled infra off, the addresses of your managed services:
--set networkPolicy.externalInfra[0].cidr=10.20.0.0/16
```

With the bundled services off and `externalInfra` empty, the default block on outgoing traffic stops the application reaching its own database.

The `api` pod is allowed to reach the internet by default, on purpose. Declarative extensions' connection tests and `load_options` dropdowns run author-written HTTP specs in the API process when a user asks, through `SafeHttpClient`, which blocks private addresses. If you use neither feature, set `networkPolicy.apiInternetEgress=false`; a connection test will then hang until it times out instead of failing cleanly.

### Client addresses and access logs

The `api` and `webhook` pods trust `X-Forwarded-For` from `config.forwardedAllowIps` (`"*"` by default), so per-address limits (the login throttle and the resume route) see the real caller, not the ingress controller. `"*"` is only right while the NetworkPolicy lets in nothing but the controller. With the policy off, set it to the controller's pod CIDR.

Resume addresses (`/webhook/resume/…`) and test-capture addresses (`/webhook/test/…`) carry a bearer token in the path. Tamtree removes it from its own access log, but the ingress controller's log is yours to set up. For ingress-nginx, use a `log-format-upstream` that logs `$uri` without those parts, or leaves out the path for `/webhook/`.

!!! warning "Your CNI decides whether any of this is enforced"
    Kubernetes only enforces NetworkPolicy if the CNI supports it. Calico, Cilium and Antrea do; kind's default kindnet and several managed defaults do not. On a CNI that ignores policy, the objects are still created and still show in `kubectl get networkpolicy`, but nothing is blocked. Check before you rely on it.

### Temporary disk

With a read-only root filesystem, only `/tmp` and `/var/tamtree/sandbox` are writable, and both are emptyDirs on the node's temporary storage. `/tmp` holds the code-package cache, up to `config.codePackages.setMaxMb` (250 MB) per package set, so it is a real limit. Both have size limits (`ephemeral.tmpSizeLimit`, `ephemeral.sandboxSizeLimit`). Without them, one pod filling the node's disk evicts every pod on the node; with them, the kubelet evicts only the pod that went over its own limit.

## Settings the chart has no value for

`config:` lists the settings the chart knows about, and that list can never be complete, because new settings reach the application faster than the deployment files learn about them. Two pass-throughs reach every Tamtree role:

```yaml
extraEnv:
  - name: OTEL_EXPORTER_OTLP_TRACES_ENDPOINT
    value: http://otel-collector.observability.svc:4318

extraEnvFrom:
  - secretRef:
      name: tamtree-otel-headers
```

Highest priority first: `extraEnv`, then `extraEnvFrom`, then the chart's Secret, then the chart's ConfigMap. An override that lost to the setting it overrides would be useless.

!!! warning "Put credentials in `extraEnvFrom`, never `extraEnv`"
    `extraEnv` values are plain text: they end up in your `values.yaml`, your Git history, the release and `helm get values`. `OTEL_EXPORTER_OTLP_HEADERS` is the obvious trap, because it carries an auth token. Put it in a Secret and refer to it with `extraEnvFrom`.

### Checking values

`values.schema.json` is checked on every `helm install`, `upgrade`, `template` and `lint`, and its top level is closed: an unknown top-level key fails the install instead of being ignored. Charts usually leave the top level open so unknown keys pass through to other charts; this one depends on no other charts, so an unknown top-level key is always a typo, and a misspelled setting that silently never applies is the worst kind of configuration bug.

One level down, `config`, the worker pools and the bundled-services blocks stay open, so adding a setting needs a change to only one file.

## Autoscaling

KEDA scales each worker pool by the backlog on its Temporal queues, with one `ScaledObject` per pool. Install KEDA across the cluster; the chart does not include it. With `keda.enabled=false`, the pools run at their fixed `replicas` and no `ScaledObject` is created.

Only the `tamtree-system` batch pool can scale to zero. The pools that must answer quickly keep one replica running, because a run that waits for a pod to be scheduled has already missed any interactive response time.

Nothing scales `api` or `webhook`; each preset runs a fixed pair.

## Monitoring

`metrics.serviceMonitor.enabled` and `metrics.prometheusRule.enabled` work with kube-prometheus-stack. Both also only take effect when the Prometheus Operator's CRDs exist, so leaving them on cannot break an install on a cluster without the operator. [Monitoring](../keep-it-running/monitoring.md) is the full guide.

Workers only serve `/metrics` when `config.metricsPort` is not zero (a worker has no HTTP server of its own), so the worker `PodMonitor` is only created when you set it. `prometheus_client` keeps metrics per process, so the API's `/metrics` only has the API's counters.

## Known limitations

- JavaScript Code steps do not run. The sandbox limits each run to 64 processes (`RLIMIT_NPROC = 64`), fewer than Deno needs for its worker threads, so a JavaScript Code step fails to start on any Linux host, Compose included. Python Code steps are not affected (finding 26 in [Deployment review](../../contributing/ship-it/deployment-review.md)).
- A worker does not signal when it is ready. It logs nothing at start-up and the chart sets no probes for it, so Kubernetes marks a worker pod Ready before it has registered with Temporal. During a rolling update, a pool with `minReplicas: 1` can briefly have nothing serving its queues. Setting `config.metricsPort` gives the worker an HTTP server, so a probe becomes possible; that works around the problem without fixing it (finding 27 in [Deployment review](../../contributing/ship-it/deployment-review.md)).
- `tamtree compile` does not work inside the production image. That is correct (services never import the authoring SDK), but the command is still listed where it always fails.
- Qdrant cannot be reached from the production image. Its adapter is a development-only plugin; to use it, declare it in your plugin set and rebuild.

## Next

- [Infrastructure as code](infrastructure-as-code.md) to build the cluster and services from code.
- [Monitoring](../keep-it-running/monitoring.md) and [Backup and restore](../keep-it-running/backup-restore.md) before you depend on it.
- [Sizing](../size-and-cost/sizing.md) to plan the size.
