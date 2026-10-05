# Deployment review

Look up a known gap between what Tamtree's deployment files ship and what a production self-hosted instance needs, and what was decided about it.

!!! info "Before you start"
    For people changing `deploy/`, the Helm chart, the OpenTofu stacks or the image. Read the summary table first, then only the findings you need.

This is a dated record. Every claim in it was read at commit `46f1686` on `main` (2026-07-27), and claims that something is missing were checked by searching the whole repository. Findings were added after that date too, and many cite their own commits. The code has moved since, so check a finding against the current code before you act on it. The page is kept as written, so it is exempt from the docs lint and still uses the planning codes of the time: P*n* is a phase of the deployment-infrastructure work, D-DI*n* is one of its decisions, and § numbers point to sections of this page or of the [architecture document](../../architecture.md).

Every gap has a disposition, so each one has an owner.

**Dispositions** are one of:

| | Meaning |
|---|---|
| **fixed in P*n*** | A phase of the deployment-infrastructure workstream closes it. The phase number is the commitment. |
| **documented** | The behaviour is correct but surprising; the fix is that we say so, with a link. |
| **deferred** | Deliberately not doing it, with a reason. |
| **referred** | A real defect, but not deployment's to fix. Recorded here so it is not lost. |

---

## Summary

| # | Gap | Disposition |
|---|---|---|
| 1 | No single-server production shape — no TLS, no reverse proxy anywhere in `deploy/` | fixed in P2 |
| 2 | Unpinned images in every shape | fixed in P2 (Compose) + **P5.4** (the chart's two, which P2 missed) |
| 3 | Compose secrets ride the environment and are readable from `docker inspect` | fixed in P2 |
| 4 | No backup or DR story at all | fixed in P3 |
| 5 | No monitoring deployment — no Prometheus, dashboards, alerts or exporters | fixed in P4 |
| 6 | Helm resource requests are unvalidated guesses; Compose has no limits | measured in P1, applied in P2/P5 |
| 7 | Chart lacks production posture — no PDB, no topology spread, no NetworkPolicy | fixed in P5 |
| 8 | Bundled k8s infra is hand-rolled, with a default MinIO password | password **fixed in P5.4**; sub-chart migration **declined** (D-DI15 retracted, see §8) |
| 9 | No infrastructure-as-code | fixed in P6/P7 |
| 10 | No cost documentation anywhere | fixed in P8 |
| 11 | No SaaS reference architecture | fixed in P9 |
| 12 | Spec contradiction: "six slim per-service images" vs one multi-role image | **closed — D-DI9 measured and confirmed** (§12); spec amendment pending |
| 13 | Spec contradiction: `scale` profile "requires S3" vs shipped `file://` | resolved by decision, spec amendment pending |
| 14 | No upgrade or rollback runbook for any shape | fixed in P2 (Compose) + P5 (Helm) |
| 15 | Qdrant is advertised in deploy artifacts but unreachable from the production image | documented + fixed in P2.5 |
| 16 | ~20 settings exist in code and in no deploy artifact | fixed in P2.5 + P5.5 |
| 17 | `values.schema.json` validates almost nothing added since July | fixed in P5.5 |
| 18 | No CI gate on plugin-set drift | fixed in P2.5 |
| 19 | K8s writability and ephemeral-disk sizing are unverified — **the chart ran every pod as a uid that does not exist in the image** | **fixed in P5.2** |
| 20 | The API process now makes arbitrary outbound HTTP | fixed in P5.2 |
| 21 | The `webhook` component never reports its plugin-set hash | **referred** |
| 22 | The curated Media node needs `ffmpeg`, which the image does not install | **referred** |
| 23 | Nothing creates future table partitions — trace rows drop silently after ~2 months | **referred**, visibility owned by P2.3/P3.3/P4.2 |
| 24 | `journey.sh` is documented as release-blocking CI and is in no workflow | **referred** |
| 25 | **The production image did not build at all** — two workspace members were never copied | **fixed in P1.2** |
| 26 | **The JavaScript Code node cannot start on any Linux deployment** — `RLIMIT_NPROC=64` is below what Deno needs; macOS ignores the limit and CI never installs Deno, so the tests skip | **referred** |
| 27 | **A worker gives no sign that it has started** — no logs, no probes, so k8s reports Ready before it polls | **referred** |
| 28 | **The API never recovers from a failed DB authentication** — every fresh `helm install` hits it; `/api/health` stays 200 throughout | mitigated in **P5.2**, root cause **referred** |
| 29 | **The published image was amd64-only** — the multi-arch defaults of P7 would have made every pod unschedulable | **fixed in P7** |
| 30 | **The chart made keyless S3 access impossible** — it emitted a placeholder `AWS_ACCESS_KEY_ID` that shadowed IRSA | **fixed in P7.1** |
| 31 | GKE cannot use Workload Identity for the object store — the app speaks S3 and GCS's S3 API needs HMAC keys | **design constraint, documented in P7.2** |
| 32 | The chart had no `priorityClassName`, so a multi-tenant cluster could not rank the control path above tenant workers | **fixed in P9.3** |

---

## 1. No single-server production shape

Between the four-container quickstart and a full Kubernetes install there is nothing. There is no
reverse proxy in the repo at all: `grep -rli "caddy\|traefik\|nginx" deploy/` matches only
`deploy/helm/README.md`, and that is prose. So a self-hoster who wants one VM with HTTPS is on
their own for TLS termination, certificate renewal, and keeping app ports off the public interface
— the flagship `docker-compose.yml` publishes the app directly.

**Disposition: fixed in P2.** A production overlay with Caddy for automatic Let's Encrypt
issuance and renewal, app ports unpublished, resource limits, a systemd unit, and runbooks.

## 2. Unpinned images

`:latest` in production is not a version, it is a promise that your next `docker compose pull` is
a surprise.

| Image | Where |
|---|---|
| `temporalio/auto-setup:latest` | `deploy/docker/docker-compose.yml:86` |
| `temporalio/admin-tools:latest` | `deploy/docker/docker-compose.yml:112` |
| `ollama/ollama:latest` | `deploy/docker/docker-compose.yml:185` (`local-ai` profile) |
| `qdrant/qdrant:latest` | `deploy/docker/docker-compose.yml:195` (`qdrant` profile) |
| `minio/minio:latest` | `deploy/helm/tamtree/values.yaml` — **the chart, not Compose** |
| `minio/mc:latest` | `deploy/helm/tamtree/templates/infra-minio.yaml` — **the chart, not Compose** |
| `jaegertracing/all-in-one:latest` | `deploy/observability/docker-compose.jaeger.yml:11` |

Tamtree's own image is already pinned and published properly — `release.yml` pushes a versioned
GHCR image and chart on `v*.*.*` tags with a version-agreement check. The gap is entirely in the
dependencies.

**Disposition: fixed in P2 (Compose) and P5.4 (the chart).** Everything gets an exact tag; upgrades
become an explicit tag bump. Jaeger is pinned **and** labelled dev-only — it is a local trace-trial
asset (all-in-one, traces in memory, lost on restart), not a production shape.

**Worth recording, because the same mistake is easy to repeat:** P2 fixed the five Compose rows and
this document was marked "fixed in P2", but the two chart rows were still `:latest` — the fix
matched the shapes P2 was working in, not the list. P5.4 closed them and added a render test that
fails on any `:latest` or untagged image anywhere in the chart, so the gap cannot reopen quietly.
P5.2 separately found the chart pinning `temporalio/admin-tools:1.28.1`, **a tag that does not
exist** (admin-tools publishes compound tags only), which is the other half of the same lesson:
pinning is worth nothing unless the pin is checked against the registry.

## 3. Compose secrets are readable from `docker inspect`

`TAMTREE_ROOT_KEY` (credential encryption), `TAMTREE_JWT_SECRET` (sessions) and three runtime
database URLs with embedded passwords all ride the shared `x-app-env` anchor
(`deploy/docker/docker-compose.yml:24-56`). Anything in a container's environment is visible to
any user who can run `docker inspect`, and lands in shell history when set inline.

**Correction to an earlier version of this review:** it claimed `docs/self-hosting.md` already
documents this caveat. It does not. That page's "Secrets & transport" section
(`docs/self-hosting.md:293-302`) says the two secrets are required, that boot refuses weak values,
and "never commit them" — it never mentions environment visibility. So this is an undocumented
exposure, not a documented one.

**Disposition: fixed in P2.** Compose `secrets:` for sensitive values, with the residual caveats
stated plainly.

## 4. No backup or DR story

`pg_dump`, `restic` and `wal-g` appear **nowhere** in the repository. RPO and RTO are undefined for
the app database, the Temporal database, and the object store. Two things make this worse than a
missing script:

- Migration 0048 creates `CREATE SCHEMA threads AUTHORIZATION tamtree_threads` with no grant to
  the app or engine roles, so a dump taken as the app role **silently omits conversation state**.
  It succeeds, it is quiet, and it is incomplete.
- The app database now carries the month-partitioned `run_events` table (migration 0056), which is
  the highest-growth table in the schema.

**Disposition: fixed in P3** — a backup sidecar, a restore script, RPO/RTO tiers, and a CI restore
smoke test. A backup that has never been restored is not a backup.

## 5. No monitoring deployment

`/metrics` has existed since P9.5 and exposes eight application metrics today
(`packages/server/tamtree_server/telemetry.py`): `tamtree_runs_total`,
`tamtree_run_duration_seconds`, `tamtree_steps_total`, `tamtree_tokens_total`,
`tamtree_cost_usd_total`, `tamtree_code_package_cache_total`,
`tamtree_code_package_build_seconds`, `tamtree_trace_export_total`. Nothing scrapes them. There is
no Prometheus, no Grafana, no dashboard, no alert rule, no Postgres or Redis exporter, and no
`ServiceMonitor`/`PrometheusRule` seam for clusters running kube-prometheus-stack.

**Boundary with in-product observability.** The observability workstream (merged `46f1686`) owns
the *product* side: persisted run events, span hierarchy, prompt capture, the OTLP export seam, the
run-detail UI, and [Watching your workflows run](../../user-guide/runs/watching-runs.md) as the operator guide for
trace **export**. This review's P4 owns the *infra* side: shipping and wiring the metrics stack,
exporters, dashboards and alert rules. That split is by agreement, not by omission — trace export
and metrics deployment are different problems, and the observability plan explicitly left OTLP
metrics export and alert channels out of scope.

**Disposition: fixed in P4.**

## 6. Resource sizing is guesswork

`deploy/helm/tamtree/values.yaml` carries per-service requests and limits that were never measured,
and the Compose files set no limits at all (`mem_limit`, `cpus`, `deploy.resources` appear in none
of them). There is no published "runs per vCPU", no memory-per-service figure, and nothing an
operator can use to choose an instance type.

**Disposition: measured in P1** — see [Sizing](../../self-hosting/size-and-cost/sizing.md), which also lists which chart defaults
the measurements contradict. Applied to Compose in P2 and to `values-small/medium/large` presets
in P5.

## 7. The chart has no production posture

`grep -rli "poddisruptionbudget\|topologySpread\|NetworkPolicy" deploy/helm/` returns nothing. The
chart renders, installs, and passes a kind smoke — and will happily schedule every replica of a
service onto one node, let a drain take them all down at once, and permit unrestricted pod egress.

**Disposition: fixed in P5.**

## 8. Bundled Kubernetes infrastructure is hand-rolled

Postgres, Redis and MinIO ship as hand-written templates (`infra-postgres.yaml`, `infra-redis.yaml`,
`infra-minio.yaml`) rather than maintained upstream charts, and the bundled MinIO has a default
root password of `tamtree-minio-dev` (`deploy/helm/tamtree/values.yaml:276`) — fine for the demo it
was written for, dangerous the first time someone ships it.

**Bitnami catalog risk, for whoever does the migration:** Broadcom deprecated Bitnami's free public
image catalog in August 2025 in favour of paid Bitnami Secure Images, freezing the old public
images on `docker.io/bitnamilegacy` where they are unmaintained. So "use the Bitnami sub-chart"
must never mean "use its default image". Pin explicit maintained upstream images, and treat
Bitnami Secure Images as the paid hardened option.

**Disposition: password fixed in P5.4.** Empty by default, generated into the release Secret, read
by reference rather than rendered inline.

**The sub-chart migration is declined — D-DI15 is retracted (owner decision, 2026-07-28).** The
hand-rolled templates stay. The evidence that drove it is below; the short version is that D-DI15's
central rule ("adopt the charts, override the images to maintained upstream") cannot be carried out,
so the decision was between three costs nobody wanted and the status quo.

**What we give up by declining:** the sub-charts' HA features — Postgres replication, Redis
Sentinel. That is a smaller loss than it looks, because the `medium` and `large` presets already
push operators to managed Postgres and Redis, where HA is the provider's job. The bundled infra
exists for demos and the kind smoke, and a demo does not need Sentinel.

**What we keep:** ~200 lines of templates we own and can read, pinned to maintained upstream images
(`pgvector/pgvector`, `redis:7-alpine`, `minio/minio:RELEASE.x`), no third-party catalog policy in
our supply chain, and a chart that lints and templates offline with no `helm dependency build`.

### P5.4 findings — what the Bitnami charts actually look like today (2026-07-28)

D-DI15's rule was: adopt the Bitnami sub-charts, but override every image to a **maintained
upstream** one (`docker.io/library/redis:7.x`, `minio/minio:RELEASE.x`), never `bitnamilegacy`.
Checked live, that rule is **not implementable**, for two independent reasons.

**1. The current charts default to unpinned `:latest`.**

| Chart | Version | Default image |
|---|---|---|
| `redis` | 27.0.18 | `registry-1.docker.io/bitnami/redis:`**`latest`** |
| `postgresql` | 18.8.1 | `registry-1.docker.io/bitnami/postgresql:`**`latest`** |
| `minio` | 17.0.21 | `docker.io/bitnami/minio:2025.7.23-debian-12-r3` |

That is the post-August-2025 catalog policy showing through: versioned free images moved to
`bitnamilegacy` (frozen, unpatched) and the free `bitnami/*` tags collapsed to a moving `latest`.
Adopting these as-is would reintroduce §2 — the gap P2 and P5.4 just closed — in the same release
that closes it.

**2. The charts are structurally coupled to the Bitnami image layout**, so the override escape
hatch does not work. Rendering the `redis` chart shows the container is not "redis with some
config"; it is a Bitnami filesystem contract:

```
command:  /opt/bitnami/scripts/start-scripts/start-master.sh
mounts:   /opt/bitnami/redis/mounted-etc, /opt/bitnami/redis/etc/, /opt/bitnami/redis/secrets/
config:   loadmodule /opt/bitnami/redis/lib/redis/modules/redisearch.so
user:     runAsUser 1001
```

The start script copies config into `/opt/bitnami/redis/etc/` and execs redis with
`--include /opt/bitnami/redis/etc/redis.conf`. Point `image.repository` at `library/redis` and none
of those paths exist, so the pod fails at exec. The same coupling is present in the other two
charts (9 Bitnami-path references in `postgresql`, 8 in `minio`), plus the same hardcoded uid 1001.

So the four available options are:

| Option | Cost |
|---|---|
| Bitnami charts + `bitnami/*:latest` | Unpinned production images. Reopens §2. |
| Bitnami charts + `bitnamilegacy/*` pinned | Frozen, unpatched images. D-DI15 says never. |
| Bitnami charts + Bitnami Secure Images | Paid. Forces a licence decision on every self-hoster. |
| **Keep the hand-rolled templates** | Status quo. Already pinned to maintained upstream images; ~200 lines we own; no Postgres HA, no Redis Sentinel. |

Reproduce:

```sh
helm show values oci://registry-1.docker.io/bitnamicharts/redis | grep -A3 '^image:'
helm template r oci://registry-1.docker.io/bitnamicharts/redis --set architecture=standalone \
  | grep -E 'image:|/opt/bitnami/scripts|runAsUser'
```

The plan already anticipated a partial version of this — "if it fights back, keep the hand-rolled
`infra-postgres.yaml`; that is an acceptable outcome". The finding is that it fights back for **all
three**, and for a reason no amount of values-plumbing gets around.

## 9. No infrastructure-as-code

`deploy/` contains `docker/`, `helm/`, `load/` and `observability/`. There is no Terraform,
OpenTofu, Pulumi or CloudFormation anywhere, and the architecture spec defers Terraform to
post-v0.1.

**Disposition: fixed in P6 and P7**, overriding that deferral: an OpenTofu module set covering
single-VM (Hetzner, DigitalOcean), managed Kubernetes (EKS, GKE), and a plan-only SaaS reference.
OpenTofu rather than Terraform because Terraform ≥ 1.6 is BUSL-licensed and 1.5.x is end-of-life.

## 10. No cost documentation

Nothing in the repository tells a self-hoster what any shape costs per month, which bring-your-own
choices are cost traps, or when Temporal Cloud becomes cheaper than running it yourself.

**Disposition: fixed in P8 — [costs.md](../../self-hosting/size-and-cost/costs.md).** Three worked bills (Hetzner ≈€12.78,
DigitalOcean ≈$108.90, EKS ≈$288.35 verified), nine cost traps each with its formula rather than a
verdict, a storage-growth forecast from the 54 075-run measurement, and a decision tree for
choosing a shape. Every price is a list price read from the provider's own page on **2026-07-28**
with a link to re-check; where a pricing page could not be read, the row carries a link and **no
number** rather than an invented one.

Three things the exercise turned up that were not part of the gap as written:

- **Hetzner repriced on 15 June 2026** — x86 up 2.4–2.75×, Arm up ~1.31×. Arm is now roughly a
  third of the x86 price for identical vCPU and RAM, and §29's multi-arch work is what makes it
  usable. The single-VM stack's `cpx31` default predates both facts.
- **GKE's free tier is zonal-only**, which makes a regional cluster ≈$73/month more expensive than
  §7.2's own note claimed. Corrected in the stack, its README and terraform.md.
- **Nothing purges the object store.** Temporal plateaus at the chart's 72h namespace retention;
  run artefacts do not, accumulating ~70 GB/year at a million runs a month. It is a housekeeping
  problem well before it is a cost one, but nothing in the product addresses it.

The Temporal Cloud crossover is published with its formula and three worked points, and carries the
caveat that it is **currently academic** — §31's sibling finding is that the application cannot
authenticate to Temporal Cloud at all, so both stacks refuse the mode.

## 11. No SaaS reference architecture

`ee/` is a licensing boundary with nothing behind it. There is no tenancy topology, no per-tenant
cost model, and no answer for hosted Code-node execution.

**Disposition: fixed in P9 — [saas-reference.md](../../self-hosting/advanced/saas-reference.md)** plus a validate-only stack,
as a reference architecture and not a supported product.

The load-bearing constraint it adopts is that **the hosted posture must not fork the chart**:
everything it needs is a toggle the chart already has, or it is an upstream chart issue. A forked
chart would mean the hosted deployment stops being a test of the OSS one.

Two things the design had to state plainly rather than assume:

- **Pooled tenancy is four parts software fairness to one part enforcement.** RLS with a non-owner
  `NOBYPASSRLS` role is a real boundary; the run quotas, rate limits and queue caps are fairness.
  Every pooled tenant still shares a process, its memory and its connection slots.
- **A dedicated worker pool is not a security boundary.** It isolates execution, not what code may
  run — the same image with the same grants. DP-T commits to publishing exactly that, and no tier
  table here may imply otherwise. DP-T itself is **planned and unstarted**, so the dedicated tier
  is described in the future tense throughout.

Also recorded: **Postgres contention is reachable by no worker-level control**, which is what makes
schema-per-tenant the second scaling seam rather than a distant one.

## 12. Spec contradiction: image strategy

The architecture spec says, at §4:

> Helm deploys six Deployments from six slim per-service images; every pod runs exactly **one**
> service.

and again in §9 (WS8):

> **Helm:** **six Deployments from six slim per-service images** (uv workspaces make per-service
> dependency sets buildable; every pod runs exactly one service […])

What shipped is **one multi-role image**. `deploy/docker/Dockerfile` builds a single image with
`ENTRYPOINT ["tamtree"]`; the role is selected by the command. The chart runs six Deployments — but
all six from that one image.

**Disposition: resolved in the shipped code's favour.** One image for v0.x: one artifact, one CI
matrix, one shared layer cache. Per-service images become a measured-trigger deferral — build them
only if the image exceeds 1.5 GB compressed or cold start exceeds 20 s, measured in P5.3 against
the stock image with an empty plugin set. The spec is amended to match. Note the image is no longer
a fixed target: it carries a build-time third-party-plugin stage whose contents are
operator-variable.

### P5.3 measurement — the trigger is nowhere near firing, and D-DI9 is closed

**Owner decision, 2026-07-28: keep the single multi-role image.** The measurement below is the
basis; D-DI9's deferral trigger is now closed rather than pending. What remains is the spec
amendment — §4 and §9 (WS8) still say "six slim per-service images" and must be reworded to match
what ships and what was measured.


Measured 2026-07-28 on the stock image with an empty plugin set. Both thresholds are missed by a
wide margin, so **the single multi-role image stands** and per-service images stay deferred.

| Threshold | Measured | Headroom |
|---|---|---|
| Compressed size > **1.5 GB** | **226 MB** (arm64), **227 MB** (amd64) | uses **15%** of the budget |
| Cold start > **20 s** | **3.7–3.9 s** (container create → first 200 from `/api/health`, 4 boots) | uses **19%** of the budget |

The task also asked for "container create → **worker** polling". **That number could not be taken,
and the reason is itself a finding — see §27.** The gate resolves on the api figure regardless:
both roles run the same image and the same import graph, so the image's start cost is what was
being measured, and it is 3.8 s against a 20 s threshold.

```sh
# compressed size, per arch (registry-equivalent: gzipped layers)
docker save tamtree:local | gzip -c | wc -c
docker buildx build --platform linux/amd64 -f deploy/docker/Dockerfile -t tamtree:amd64 --load .

# cold start, with infra already up so only the app process is timed
docker compose -f docker-compose.yml -f docker-compose.scale.yml rm -sf api
# time `up -d api` until curl -fsS localhost:8000/api/health succeeds
```

**Do not confuse this with `sizing.md`'s 15.1–15.4 s.** That figure times a whole
`docker compose up` — image create plus the `migrate` and `provision-roles` jobs — which is the
number an operator waits through on a first boot. D-DI9's gate is about the *image*: how long one
container takes to become ready once infrastructure exists, which is what a rolling update or a
scale-up actually pays. That is 3.8 s.

Layer breakdown (uncompressed, arm64 — the two layers worth knowing):

| Layer | Size |
|---|---|
| `COPY /app/.venv` (Python dependency tree) | **511 MB** |
| Deno runtime download | **96.7 MB** |
| Debian base + Python build | ~59 MB |
| Frontend `dist` + widget + examples | ~2.6 MB |

Splitting per-service would attack the 511 MB venv, since that is where per-service dependency sets
would diverge. At 226 MB compressed there is nothing to buy: the pull is not the bottleneck, and a
single image keeps one artifact, one CI matrix and one layer cache. **Re-measure if an operator
ships heavy third-party plugins** — the plugin stage is build-time and operator-variable, so this
number is ours, not theirs.

## 13. Spec contradiction: the `scale` profile's object store

The spec says, at §9 (WS8):

> Profiles: `scale` (six services split into separate containers of the same image; **requires an
> S3-compatible object store — startup refuses `file://` in any multi-node shape**, A5/§18.1 […])

What shipped is `docker-compose.scale.yml` running on `file:///data/objects` over one shared named
volume. That is not a violation: the overlay splits services across containers on **one Docker
host**, so a shared volume is genuinely single-node, and the `TAMTREE_MULTI_NODE=true` boot refusal
is untouched. The spec sentence conflates "split into containers" with "multi-node".

**Disposition: resolved by amendment.** The spec is corrected to read: single-Docker-host `scale`
keeps `file://`; **multi-host** requires an S3-compatible store. The `minio` profile added in P2
is the shipped answer for that case.

## 14. No upgrade or rollback runbook

No shape documents how to upgrade or roll back. The correct Compose sequence has a step that is
easy to miss and fatal when missed:

1. Back up (P3).
2. Pull the new pinned tag.
3. `migrate`.
4. **`provision-roles`** — the app no longer connects as the migration owner, and a production boot
   *refuses* to start if a runtime URL resolves to a superuser or `BYPASSRLS` role. Skipping this
   is not a degraded start; it is no start.
5. If the plugin set changed: `tamtree plugin export-requirements`, then rebuild the image.
6. Restart: `make plugins-recycle` (Compose) or `helm upgrade --atomic` (Kubernetes).
7. `tamtree plugin rollout --wait` — the convergence gate.

Do not skip step 3 on the grounds that "no schema changed": migration `0057` is grants-only, and
without it a role-split instance fails every side-effecting tool call's idempotency lookup with
`InsufficientPrivilegeError` — at runtime under load, not at boot.

Rollback is the previous **image tag** only. Migrations are additive, so the N−1 application runs
against the N schema; there are no down-migrations.

**Disposition: fixed in P2 (Compose) and P5 (Helm).**

## 15. Qdrant is advertised but unreachable

The Qdrant adapter was extracted to `plugins/tamtree-vectorstore-qdrant/` as a **dev-only**
dependency. The production image cannot load it: `deploy/docker/Dockerfile` runs
`uv sync --frozen --no-dev --no-editable` (lines 49, 60) and never copies `plugins/`. Meanwhile
`TAMTREE_QDRANT_URL` is still advertised in `deploy/docker/docker-compose.yml:48`, both
`.env.example` files, and `deploy/helm/tamtree/templates/configmap.yaml:20`, and the flagship
compose still ships a `qdrant` profile. An operator can set the URL, start the profile, see a
healthy Qdrant container — and get pgvector.

**Disposition: documented + fixed in P2.5.** The production path is the plugin-set loop: declare
`tamtree-vectorstore-qdrant` in the plugin set, `tamtree plugin export-requirements`, rebuild the
image. The compose profile stays but is marked dev-only in place, and the `TAMTREE_QDRANT_URL`
comment stops implying the stock image can reach it.

*This disposition is the executor's call, not an owner decision.* Removing the profile and the
variable outright is the cleaner alternative and remains open — it would need a CHANGELOG entry for
anyone already using it.

## 16. Settings that exist in code and in no deploy artifact

About twenty settings are readable by the application and appear in no `.env.example`, no compose
`x-app-env` anchor, and no Helm ConfigMap. The consequential ones:

- **`TAMTREE_PLUGINS_ALLOWED`** — the boot allowlist. **Empty means allow-all**, and
  `docs/self-hosting.md` requires it for any shared install. Absent from every artifact.
- **`TAMTREE_DEPLOYMENT_PROFILE`** — `self_host` (default) or `hosted`; the latter refuses
  subprocess Code-node execution, the in-editor Run Code endpoint, curated Media, and the entire
  plugin-set surface.
- `TAMTREE_PKG_CACHE`, `TAMTREE_CODE_PKG_SET_MAX_MB`, `TAMTREE_CODE_INSTALL_TIMEOUT_S`,
  `TAMTREE_BINARY_GC_TTL_DAYS`, `TAMTREE_ASSET_PRESIGN`, `TAMTREE_ASSET_URL_TTL_S`, the three
  polling caps, `TAMTREE_LOG_LEVEL`, `TAMTREE_METRICS_PORT`, `TAMTREE_ROOT_KEY_PREVIOUS`,
  `TAMTREE_ALLOW_WORKSPACE_CREATE`, the Code-node rate limits.
- The OTel trio — `TAMTREE_OTEL_CONTENT`, `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`,
  `OTEL_EXPORTER_OTLP_HEADERS` — read straight from the process environment rather than through
  `Settings`. `TAMTREE_OTEL_CONTENT=1` sends prompt and completion text to whatever the OTLP
  endpoint is, so it must never be defaulted on, and the headers variable carries a credential.
- Per-plugin `TAMTREE_PLUGIN_<SLUG>_*` settings, which must reach the api and worker alike.

On the Helm side this is **structural, not a missing list**: `templates/configmap.yaml` hardcodes
13 keys plus `TMPDIR`/`HOME`, and `extraEnv` appears nowhere in the chart. An operator cannot set
*any* unanticipated key without editing templates, so enumerating more keys does not fix it.

**Disposition: fixed in P2.5** (surface the keys in Compose and `.env.example`) **and P5.5** (an
`extraEnv`/`extraEnvFrom` passthrough on all three Deployments, so the gap has a floor).

## 17. The chart schema validates almost nothing

`deploy/helm/tamtree/values.schema.json` has not been touched since 2026-07-13. It validates none
of `plugins.setHash`, the three runtime database URLs, `externalDatabase.*Url`, or
`postgresql.auth.*`, and the root object has no `additionalProperties: false` — so a typo in any
of those keys passes `helm lint` silently and fails at runtime.

**Disposition: fixed in P5.5.**

## 18. No CI gate on plugin-set drift

`make plugins-requirements-check` exists (`Makefile:112`) and is wired into no workflow. Neither
the compose smoke nor the Helm smoke sets `TAMTREE_PLUGINS_ALLOWED`, exercises `plugins.setHash`,
or asserts rollout convergence. So `deploy/docker/third-party-plugins.txt` — a generated file that
must equal the render of the declared plugin set — can drift from the database with nothing
noticing.

**Disposition: fixed in P2.5**, running it inside the existing compose smoke (which already has a
database up).

## 19. Kubernetes writability and ephemeral disk

Two unverified assumptions in the current chart:

- The image sets `DENO_DIR=/app/deno-cache` (`deploy/docker/Dockerfile:117`), but the pod runs with
  `readOnlyRootFilesystem: true` and only `/tmp` and the sandbox scratch dir mounted writable
  (`deploy/helm/tamtree/templates/_helpers.tpl:75-101`). Whether JavaScript Code nodes work on
  Kubernetes needs proving, not assuming.
- The code-package cache defaults to `/tmp/tamtree-packages` at up to **250 MB per package set**
  (`packages/server/tamtree_server/code_package_store.py:47-52`) on an **unsized `emptyDir`** — a
  node disk-pressure risk, and a cold cache on every pod roll.

**Disposition: proved in P5.2 — and it was worse than "unverified".** Both assumptions were
tested by running the production image under the pod's exact posture
(`--read-only`, tmpfs on `/tmp` and the sandbox dir, dropping to the pod's uid). Findings:

1. **The chart ran every pod as a uid that does not exist in the image.** `_helpers.tpl` set
   `runAsUser: 1000`; the image's `tamtree` user is **999** (`useradd --system`). Reads still
   worked, because the venv and static assets are world-readable — which is exactly why the kind
   smoke stayed green and nobody noticed. Anything resolving a home directory or depending on
   ownership of an image-created path did not. Deno resolves its cache directory from the passwd
   entry, found none for uid 1000, and failed with *"Could not resolve global Deno cache
   directory"* before running a line of user code. **Fixed in P5.2:** the chart now renders 999.
   Verify with `docker run --rm --entrypoint id tamtree:local`.
2. **The `/tmp` and sandbox emptyDirs are now sized** (`ephemeral.tmpSizeLimit`,
   `ephemeral.sandboxSizeLimit`). Unsized, one pod filling the node's ephemeral storage evicts
   every pod on that node; with a limit the kubelet evicts only the pod that crossed its own.

**But JavaScript Code nodes still do not run on Linux, for a reason outside this chart** — see §26.

## 20. The API process makes arbitrary outbound HTTP

Declarative-extension probes and `load_options` execute author-supplied HTTP specs **in the API
process** on user request (`packages/server/tamtree_server/declarative_ops.py`, behind
`SafeHttpClient` and the private-range egress block). The API also now makes a synchronous LLM call
inside a request path for guardrail summaries. So "only workers need egress" is no longer true, and
`TAMTREE_EGRESS_BLOCK_PRIVATE` is load-bearing on the api pod.

**Disposition: fixed in P5.2** — the NetworkPolicy scope is corrected to match.

## 21. The `webhook` component never reports its plugin-set hash — **referred**

Boot reports are written for `api` and `worker` only. The `webhook` component writes no
`plugin_set_boot_reports` row, so `tamtree plugin rollout --wait` can report **converged while a
stale webhook process is still running old plugin code** — which undercuts the convergence gate the
upgrade runbooks depend on.

The complementary half of this hole is **fixed**: migration `0057` grants `tamtree_engine` the
`SELECT` it needed for its boot-report upsert, so worker reports now land. Only `webhook` is blind.

**Disposition: referred** to the extensibility track. Until it is fixed, the P2.3 upgrade runbook
states the caveat.

## 22. The curated Media node needs `ffmpeg` — **referred**

The node shells out to `ffmpeg`, which `deploy/docker/Dockerfile` does not install. It fails on the
stock image.

**Disposition: referred** to the nodes track. It is a one-line Dockerfile change, but adding a
media toolchain to the base image is a size and licence decision, not a deployment fix.

## 23. Nothing creates future table partitions — **referred**

Migration `0056_run_events.py` creates partitions for the current month and the next one only (a
`range(2)` loop at upgrade time), and the partition-maintenance workflow the architecture specifies
does not exist anywhere in the tree. The `run_events` sink is deliberately fail-soft: when an
insert finds no partition it logs and continues.

The consequence is quiet and bad. Roughly **two months after deploy, trace rows stop being
recorded while runs keep succeeding**. Four sibling tables carry the same deviation: `run_steps`,
`guardrail_events`, `usage_ledger`, `online_eval_samples`.

**Disposition: referred** for the fix — it is a schema-lifecycle defect across five tables, not
deployment work. **Owned here for visibility:** a Prometheus alert that fires *before* the newest
partition's upper bound arrives (P4.2), a check in the upgrade runbook with the
`CREATE TABLE … PARTITION OF …` one-liner (P2.3), and a restore caveat (P3.3).

## 24. A documented CI gate that does not exist — **referred**

`docs/building-a-package.md:18` stated that `examples/packages/support-triage-suite/journey.sh` "is
wired as release-blocking CI". It is referenced in no workflow; the only `journey` Make target runs
a different suite (`@tamtree/e2e`). The script is a useful local journey — it is simply not a gate,
and describing it as one means nobody notices it is not running. It also still aborts at step 9a on
a fixture-auth defect.

**Disposition: referred** — a one-line docs correction, plus a decision about whether the journey
*should* be a CI gate. Recorded here because this review inherited the false claim into its own
gate list before catching it.

**Docs half corrected 2026-08-02.** The page is now
[The package journey](../../developer-guide/package/journey.md), and it states plainly that the script is not a gate
and that nothing will run it for you. The `examples/` README carried the same claim and was
corrected with it. The open half is the decision about whether the journey *should* gate a release.

## 25. The production image did not build — **fixed**

Found by trying to build it. `docker compose build` failed at
`uv sync --frozen --no-dev --no-editable`:

```
error: Failed to determine installation plan
  Caused by: Distribution not found at: file:///app/packages/authoring
```

`uv sync --frozen` resolves the **whole workspace**, so every member listed in the root
`[tool.uv.workspace] members` must exist on disk — even members this image never installs. Three
were missing from the Dockerfile's `COPY` set: `packages/authoring`, `packages/testkit`, and
`plugins/tamtree-vectorstore-qdrant`. The first two became workspace members when the
developer-platform work merged (`e319342`, 2026-07-25); the Dockerfile's last change predates that
and its comment still read "all 9 members".

So the production image had been unbuildable for two days, which also means the `build-image` CI
job — and every job downstream of it, including both smokes — cannot have been passing on `main`.

**Disposition: fixed here** (P1.2, in `deploy/docker/Dockerfile`), because it is a `deploy/` file
and every measurement, smoke and phase in this workstream is blocked without it. Manifest-only
copies are enough: uv needs the member to *resolve*, not to install.

**Two things this surfaced that are working as designed, and one to watch:**

- Not shipping `tamtree_authoring` in the runtime image is correct — import-linter Rule 6 forbids a
  service depending on the authoring SDK, and `tamtree compile` deliberately shells out to
  `python -m tamtree_authoring` as a subprocess rather than importing it.
- Which means `tamtree compile` is offered by the CLI inside the production image and **cannot
  work there**. Harmless (it is a developer-machine verb) but worth either hiding or erroring
  clearly. Not fixed here.
- Nothing in the repository would have caught this except building the image. If `build-image` is
  in fact red on `main`, the more interesting question is why that was not noticed — that is a CI
  signal problem, not a Dockerfile problem.

## 26. The JavaScript Code node cannot start on any Linux deployment

Found while proving §19. **`RLIMIT_NPROC = 64`** (`packages/kernel/tamtree_kernel/sandbox.py:49`,
applied in `_child_setup`) is below what Deno needs to create its worker threads, so every
JavaScript Code node dies at startup:

```
Deno could not start: unable to create worker threads.
This usually happens when running in a container with a low PID limit.
Platform: linux aarch64   Version: 2.9.3
```

Reproduce inside the image:

```sh
docker run --rm --entrypoint /app/.venv/bin/python tamtree:local -c '
import resource, subprocess
open("/tmp/m.js","w").write("console.log(1)")
p = subprocess.run(["deno","run","--quiet","/tmp/m.js"],
    preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_NPROC,(64,64)),
    env={"PATH":"/usr/local/bin:/usr/bin:/bin"}, capture_output=True, text=True)
print(p.returncode, p.stderr)'
```

This affects **every Linux shape** — Compose and Kubernetes alike, not just the hardened pod.
Two things hid it:

- **macOS silently refuses `RLIMIT_NPROC`.** `_child_setup` suppresses the refusal by design (so
  laptop development keeps working), so all 14 JavaScript tests pass on a developer machine and
  would fail on any Linux host.
- **CI never runs them.** Deno is installed in no workflow, so `needs_deno` skips the entire file.
  The one platform that would catch this is the one platform the tests never run on.

**Disposition: referred, not fixed here.** `RLIMIT_NPROC` is a SEC-D1 sandbox control; raising it
is a security decision for the nodes/extensibility track, not a deployment one. The deployment-side
recommendation is to install Deno in CI so the tests stop skipping — a gate that skips is not a
gate. Python Code nodes are unaffected.

## 27. A worker gives no sign that it has started

Found while trying to measure "container create → worker polling" for §12's D-DI9 gate. The number
could not be taken, because **nothing observable happens when a worker becomes ready**:

- **It logs nothing.** A `worker-runs` container 20 seconds after start has completely empty
  output — not a startup line, not a connection line, not a queue list.
- **It has no probes.** `deploy/helm/tamtree/templates/workers.yaml` renders neither a
  `readinessProbe` nor a `livenessProbe`, where `api.yaml` renders both. The worker has no HTTP
  server of its own to probe unless `config.metricsPort` is set, which is off by default.
- **Compose gives it no healthcheck** either — only `api` has one.

Two consequences, in order of how much they matter:

1. **Kubernetes marks a worker pod Ready the instant its container starts** — before it has
   connected to Temporal and registered as a poller. During a rolling update the old pod can
   therefore be terminated while the replacement is not yet polling. Temporal makes this mostly
   invisible (tasks queue rather than fail), but a pool at `minReplicas: 1` gets a window with no
   poller on its queues, and nothing reports that the window happened.
2. **An operator has no way to answer "is the worker running?"** short of submitting work and
   watching for it to be picked up. Every runbook instruction of the form "check the worker
   started" is currently unactionable.

**Disposition: referred.** The fix is a readiness signal from the worker process — a log line at
minimum, better a probe target once the worker is polling — and that belongs to whoever owns the
worker entrypoint, not to deployment. The chart cannot add a `readinessProbe` for a port nothing
listens on: P4.3 already declined to point a PodMonitor at one for the same reason, and a probe
against a dead port would fail the pod outright rather than merely fail to inform.

Deployment-side mitigation available today: set `config.metricsPort`, which gives the worker an
HTTP server, and a probe becomes possible. That is a workaround, not the fix.

## 28. The API never recovers from a failed database authentication

Found while running `helm-smoke` by hand (CI having been billing-blocked since 2026-07-05). It is
the reason a fresh `helm install` produces a stack that looks healthy and serves 500s.

**The sequence, which is not a race but the chart's normal ordering.** Helm creates the Deployments
*before* it runs post-install hooks. So on every fresh install the api starts, connects as
`tamtree_app`, and fails — `provision-roles` has not yet given that role a LOGIN:

```
asyncpg.exceptions.InvalidPasswordError: password authentication failed for user "tamtree_app"
```

`provision-roles` then completes and the credential becomes valid. **The api does not notice.**
Verified directly: `psql` authenticating as `tamtree_app` from inside the cluster succeeds while the
api is still returning 500 from `/api/keys` ninety seconds later, with no restart. Restarting the
pod fixes it every time.

**Why nothing catches it:**

- `/api/health` returns **200** throughout, so the pod is Ready and `kubectl rollout status` is
  clean. The readiness probe does not touch the database.
- The failure only shows on a request that needs the database — which the smoke does, and a health
  check does not.

This is the same shape as §27 and as the metrics-port defect: **healthy and not working**. Three
independent instances in one session is a pattern worth naming — readiness in this system means "the
process is up", not "the process can do its job".

**Disposition: mitigated in P5.2, root cause referred.** The chart now gates every app pod behind a
`wait-db` initContainer that waits for the *runtime credential to authenticate*, not merely for
Postgres to accept TCP — an earlier version of this fix waited on the port and did not help, because
the port was never the problem. That makes a clean install deterministic (verified: `helm install`
→ smoke passes with no restart).

The non-recovery itself belongs to whoever owns the api's connection pool. Two things worth fixing
there: retrying a failed pool rather than latching it, and making readiness reflect database
reachability so a pod that cannot serve is not reported as able to.

## 29. The published image was amd64-only — **fixed**

Found while starting P7, whose managed-Kubernetes stacks default to arm64 nodes (Graviton on EKS,
Tau on GKE) because they are meaningfully cheaper per GB of RAM, and RAM is what sizes this
product.

`release.yml` set no `platforms:`, so `docker/build-push-action` built for the runner — amd64, and
only amd64. Every published tag since the workflow landed is a single-arch image. An operator who
followed the stack defaults would have had **every pod fail to schedule**, with an error
(`no match for platform in manifest`) that points at the node rather than at the registry.

What makes this a small fix rather than a project is that the image was already written for arm64
and had simply never been built that way: the Dockerfile branches on `TARGETARCH` and carries a
published checksum for Deno's `aarch64-unknown-linux-gnu` build, and §12 above quotes a compressed
size for *both* arches. The capability existed; the workflow did not use it.

**Verified locally, both directions, because CI cannot run** (see §20):

| Check | arm64 (native on this host) | amd64 (cross-built) |
|---|---|---|
| Image builds | ✅ | ✅ |
| Reported architecture | `aarch64` | `x86_64` |
| Deno matches its pinned checksum | ✅ `2.9.3 … aarch64-unknown-linux-gnu` | ✅ `2.9.3 … x86_64-unknown-linux-gnu` |
| Native wheels import (`asyncpg`, `pydantic_core`, `cryptography`) | ✅ | ✅ |
| Studio assets present in `/app/static` | ✅ | ✅ |
| Compressed size | 227 MB | 228 MB |

**Disposition: fixed.** `release.yml` now builds `linux/amd64,linux/arm64` behind
`docker/setup-qemu-action`, and the dry-run path drops `load:` — the local image store cannot hold
a multi-platform manifest, no later step consumed the loaded image, and dropping it is what lets a
`workflow_dispatch` dry run prove *both* arches build before a tag depends on it.

One optimisation went in with it: the frontend stage is now pinned to `$BUILDPLATFORM`. It emits
static JS and CSS, which is identical whatever the image runs on, so without the pin a multi-arch
build would run the whole pnpm + Vite pipeline a second time under emulation for byte-identical
output. The cross-build in the table above is the test of that pin — its `/app/static` was produced
natively on arm64 and copied into an amd64 runtime.

**What is still unproven:** the emulated arm64 build on a GitHub runner. Locally, arm64 is the
native arch and amd64 is the emulated one; in CI that is reversed, and the slow, failure-prone part
(`uv sync` compiling under QEMU) is the one that has not run in the direction CI will run it. The
first tagged release after the billing block clears should be watched, not assumed.

## 30. The chart made keyless S3 access impossible — **fixed**

Found while writing the EKS stack, whose whole point on this axis is that the app reaches its
bucket through **IRSA** — a role assumed via a projected service-account token — with no access key
stored anywhere.

The application never passes credentials to boto3; it constructs the client bare and lets the
default chain resolve an identity, which is exactly what makes IRSA (and Workload Identity on GKE,
and an instance role anywhere else) work. But the chart's Secret emitted `AWS_ACCESS_KEY_ID` and
`AWS_SECRET_ACCESS_KEY` **unconditionally**, falling back to MinIO's defaults when no real
credential was given. In the production posture — `minio.enabled=false`, `config.objectStore`
pointed at real S3 — every pod therefore received:

```
AWS_ACCESS_KEY_ID: "tamtree"
AWS_SECRET_ACCESS_KEY: "<24 random characters>"
```

Environment credentials sit **above** the web identity token in boto3's resolution order. So this
was not a harmless placeholder that IRSA would override — it shadowed the real identity, and every
object write would have failed with `InvalidAccessKeyId` against a key that never existed. The
keyless posture was unreachable through this chart.

**Disposition: fixed in the chart, not worked around in the stack.** The two keys are now emitted
only when there is a real credential to emit: explicit values win, bundled MinIO supplies them
otherwise, and when neither applies the keys are left out of the Secret entirely. Each falls back
independently, so setting only the access key id still leaves bundled MinIO a root password to boot
on — its Deployment reads both by `secretKeyRef`, and a missing key is a pod that never starts.

Five render tests cover the four paths and the ServiceAccount annotation that carries the role ARN
(`packages/server/tests/test_helm_chart.py`). Note what the tests can and cannot show: they prove
the chart no longer emits a shadowing credential, which is the defect. They cannot prove IRSA works
end to end — that needs a cluster, and §20 still applies.

## 31. GKE cannot use Workload Identity for the object store — **design constraint, documented**

Not a defect, but it falsified a plan assumption and it changes the security posture of a whole
tier, so it belongs here.

P7.2's spec called for "GCS bucket + **Workload Identity** binding for the app's object-store
access (no static keys)" — the GCP mirror of what EKS gets from IRSA. That is not achievable with
this application, and the reason is in the application rather than in GCP.

Tamtree's object store speaks **S3**. `boto3` is the only client in the tree; there is no
`google-cloud-storage` dependency anywhere. GCS *is* reachable that way, over its S3-compatible XML
API — but that API authenticates with **HMAC keys**: an access key id and a secret, signed SigV4.
Workload Identity issues OAuth tokens for Google APIs. boto3 cannot present one, and the XML API
would not accept it.

So the two managed-Kubernetes stacks have genuinely different postures, and it is worth being
precise about why rather than letting it look like inconsistency:

| | EKS | GKE |
|---|---|---|
| Object-store credential | **None.** IRSA, via a projected service-account token | **One HMAC key**, scoped to one bucket |
| What binds it | `eks.amazonaws.com/role-arn` on the ServiceAccount | `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` |
| Workload Identity | n/a | Enabled and bound, but grants nothing today |

The GKE stack still enables and binds Workload Identity, because anything else an operator adds
(Secret Manager, Cloud SQL proxy, their own workloads) will want it, and turning it on afterwards
means recreating node pools.

**Consequences worth stating plainly.** The GKE tier has a static credential that the EKS tier does
not, living in Terraform state and in a Kubernetes Secret, and rotating it is a three-step manual
operation (taint the key, apply, roll the release). Anyone whose policy forbids long-lived object
storage credentials cannot satisfy it on GKE today. The two ways out are pointing
`config.objectStore` at real S3, or adding a GCS client to the application — the second is a
product change and is not in this subproject.

**This is what §30's chart fix was for.** The chart now emits the `AWS_*` keys only when there is a
real credential, which is exactly what lets these two postures coexist: EKS renders no keys and
reaches its role, GKE renders the HMAC key it genuinely needs. `scripts/check_tofu_chart_values.py`
asserts **both** directions, because each is the other's inverse — the EKS render must contain no
`AWS_*` keys and the GKE render must contain them. Fault-injected both ways.


## 32. The chart could not rank the control path above tenant workers — **fixed**

Found while building the SaaS reference stack, which needs exactly this to be expressible.

The chart supported `nodeSelector`, `tolerations` and `affinity` per role, and no
`priorityClassName`. On a single-tenant cluster that is a reasonable omission — everything in the
release matters equally. On a multi-tenant one it is not: when the cluster is full, the kubelet
evicts whatever is convenient, and if that is the `api` pod then **every tenant is down rather than
one**.

**Disposition: fixed in the chart, not worked around in the stack.** `priorityClassName` is now a
values key on `api`, `webhook` and each worker pool, rendered next to the scheduling controls that
were already there. Two tests: it must stay **absent by default** — naming a PriorityClass that
does not exist makes a pod unschedulable, so an empty default is the only safe one — and a worker
pool that was not given a class must not inherit another pool's.

Adding it upstream rather than patching it downstream is what keeps the SaaS reference honest. That
design's central rule is that the hosted posture must not fork the chart; a fork would mean the
hosted deployment stops being a test of the OSS one. This was the single thing the hosted posture
needed that the chart could not express, so it became a chart feature.

---

## Close-out

This review opened with 21 gaps found by reading `deploy/` against the architecture. It closes with
**32 numbered items**: 11 more were found by *building* the things the first 21 asked for, which is
the honest argument for executing a review rather than filing it.

| | Count | |
|---|---:|---|
| Fixed | **22** | rows 1–5, 7–11, 14–20, 25, 29, 30, 32 (and 6, measured then applied) |
| Decided, **spec amendment still outstanding** | **2** | rows 12 and 13 — see below |
| Documented as a design constraint | **1** | row 31 |
| **Referred to another track** | **7** | rows 21–24, 26–28 |

**Rows 12 and 13 are not finished.** Both were resolved by decision — one multi-role image
(D-DI9, measured in §12) and the `scale` profile's `file://` object store — but the architecture
still contains the sentences they contradict: "six slim per-service images" in §4 and §9, and
"requires S3" in §18.1. Until those are amended, the spec and the shipped artefacts disagree, and
the next person to read the spec will believe the spec. The amendments are drafted in the
subproject's `10-spec-amendments.md` and apply at merge.

**The seven referred items are the outstanding liability of this subproject**, and none of them is
a deployment defect — each belongs to a track that owns the code:

| # | Item | Owner |
|---|---|---|
| 21 | `webhook` reports no plugin-set hash | extensibility |
| 22 | Curated Media needs `ffmpeg` | nodes |
| 23 | Nothing creates future partitions | schema lifecycle |
| 24 | `journey.sh` documented as a CI gate that does not exist | docs / CI |
| 26 | The JS Code node cannot start on any Linux host (`RLIMIT_NPROC`) | nodes / sandbox |
| 27 | A worker gives no sign it has started | platform |
| 28 | The API never recovers from a failed DB authentication | platform |

**Three of those share one shape**, and it is worth naming as a platform concern rather than three
bugs: the metrics port that silently killed workers, the worker with no readiness signal (§27), and
the API latching a dead pool while `/api/health` returns 200 (§28). In each case *readiness in this
system means "the process started", not "the process can do its job"*. A deployment cannot fix that
from the outside — it can only stop reporting healthy things that are not.

**What no amount of review could establish.** Two limits ran through every phase and both are
still true at the end:

- **CI has been billing-blocked since 2026-07-05.** Every gate in this subproject was run locally
  in its place. The kind smoke, and the emulated arm64 build in the direction CI runs it, remain
  unexercised.
- **No stack in this repository has been applied.** There is no AWS account and no GCP project, so
  `plan` has never run against a live API for `aws-eks`, `gcp-gke` or `saas-reference`. Validation
  proves internal consistency; it cannot prove an instance class exists in your region.
