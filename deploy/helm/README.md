# Tamtree Helm chart (P10.3, WS8)

Kubernetes deployment for Tamtree — the scale/SaaS path (D3; Compose stays the
<5 min self-hosted wedge). The app tier runs as **one Deployment per role** from the
single production image (role selected by command, §18.2), with **KEDA**
autoscaling worker pools on Temporal task-queue backlog.

```
api        Deployment  studio + REST/SSE (:8000)      Service ClusterIP
webhook    Deployment  trigger ingress (:8001)        Service ClusterIP
worker-*   Deployment  Temporal task-queue pools      KEDA ScaledObject each
migrate    Job (hook)  alembic upgrade (§18.2 — never at app boot)
temporal-namespaces  Job (hook)  create tamtree-runs / tamtree-system
```

Backing services (Postgres, Redis, Temporal, S3) are **BYO-external** in
production; a **bundled single-replica** variant of each ships for demo / the
kind Helm smoke behind an `enabled` toggle (default on).

## Prerequisites

- Kubernetes ≥ 1.27, `helm` ≥ 3.
- **KEDA** installed cluster-wide (`keda.enabled=true`, the default) — it is not
  bundled. Disable with `--set keda.enabled=false` to run static replicas.
- A container registry hosting the `tamtree` image (`deploy/docker/Dockerfile`).

## Quick demo (bundled infra)

Everything (Postgres+pgvector, Redis, Temporal auto-setup, MinIO) runs in-cluster:

```sh
helm install tt deploy/helm/tamtree \
  --set image.repository=<registry>/tamtree --set image.tag=0.1.0 \
  --set secrets.rootKey="$(openssl rand -base64 32)" \
  --set secrets.jwtSecret="$(openssl rand -base64 32)"
kubectl port-forward svc/tt-tamtree-api 8000:8000   # studio at :8000
```

The bundled infra is **demo-grade only** (single replica, in-chart credentials).

## Quick setup from a release tag

To try a specific release on a local cluster (docker-desktop by default),
isolated from anything else installed there:

```sh
make setup-helm TAG=v0.1.0-pre.6                        # or: deploy/quick-setup/helm.sh v0.1.0-pre.6
make setup-helm TAG=v0.1.0-pre.6 ARGS="--context kind-dev --values my-values.yaml --set api.replicas=2"
make setup-ls                                           # every quick-setup stack, URL and status
make setup-down TAG=v0.1.0-pre.6 ARGS=--helm            # scale to 0; release, PVCs and namespace kept
make setup-down TAG=v0.1.0-pre.6 ARGS="--helm --purge"  # uninstall and delete the namespace and its data
```

The script checks the tag out into its own worktree, builds `tamtree:<tag>`
from it (once; `--rebuild` forces it) and installs **that tag's own** chart as
release `tt` with `values-small.yaml` (or `--values`), `image.pullPolicy=Never`
and KEDA off, the same flags as CI's kind job. docker-desktop's cluster uses
the local image store; on a `kind-*` context the image is `kind load`ed first.

**Isolation.** The tag becomes a slug (`v0.1.0-pre.6` → `v0-1-0-pre-6`) and the
release lives in namespace `tt-<slug>`, labelled
`tamtree.io/quick-setup=<tag>`. The script refuses a namespace of that name
without the label, and never touches other namespaces. The chart has no
cluster-scoped objects, NodePorts or hostPorts, so tags run side by side. Every
`helm` and `kubectl` call names `--kube-context` explicitly.

The API is reached through a `kubectl port-forward` on `127.0.0.1`, on the
first free port block from 18000 (shared with the Compose quick setup). Open
the studio at `http://<slug>.localhost:<port>`: browsers scope cookies by
host, so signing in to one tag does not sign you out of another. The
port-forward stops if the api pod restarts; re-run the script to restore it.

**State** lives in `~/.tamtree-quick-setup/helm/<slug>/` (`TAMTREE_QUICK_STATE`
moves it): the generated `rootKey`/`jwtSecret` values file (mode 600; if it is
lost they are read back from the release's Secret) and the port-forward's pid
and log.

**Signing in.** On a new stack the script creates the first account through
the app's sign-up (`admin@tamtree.test`, with a generated password), keeps it
in the stack's `admin` file (mode 600) and prints it after every run, with the
`make setup-down` commands to stop and clean up. The `make dev` sign-in does
not exist here: release stacks run with `TAMTREE_ENV=prod`, where
`tamtree seed --dev` refuses to run.

**Re-running a tag upgrades its release in place** (`helm upgrade`, next
revision): same secrets, same port, PVCs kept. Moving a release *back* to an
older tag is not supported. Start that tag as its own stack instead.

## Production

Turn the bundled infra **off** and point at managed services; supply secrets via
a pre-created Secret (`secrets.existingSecret`, SEC-A3):

```sh
kubectl create secret generic tamtree-prod \
  --from-literal=TAMTREE_ROOT_KEY=… --from-literal=TAMTREE_JWT_SECRET=… \
  --from-literal=TAMTREE_DATABASE_URL=postgresql+asyncpg://tamtree:…@pg/tamtree \
  --from-literal=TAMTREE_DATABASE_URL_RUNTIME=postgresql+asyncpg://tamtree_app:…@pg/tamtree \
  --from-literal=TAMTREE_ENGINE_DATABASE_URL=postgresql+asyncpg://tamtree_engine:…@pg/tamtree \
  --from-literal=TAMTREE_THREADS_DATABASE_URL=postgresql+asyncpg://tamtree_threads:…@pg/tamtree \
  --from-literal=AWS_ACCESS_KEY_ID=… --from-literal=AWS_SECRET_ACCESS_KEY=…

helm install tt deploy/helm/tamtree \
  --set image.repository=<registry>/tamtree --set image.tag=0.1.0 \
  --set postgresql.enabled=false --set redis.enabled=false \
  --set temporal.enabled=false --set minio.enabled=false \
  --set externalRedis.url=rediss://cache.internal:6380/0 \
  --set config.temporal.address=temporal-frontend.temporal.svc:7233 \
  --set config.objectStore.bucket=my-tamtree-bucket \
  --set config.objectStore.region=us-east-1 \
  --set secrets.existingSecret=tamtree-prod \
  --set ingress.enabled=true --set ingress.className=nginx \
  --set ingress.host=tamtree.example.com --set ingress.tls.secretName=tamtree-tls
```

- **Temporal**: install the [official Temporal Helm chart](https://github.com/temporalio/helm-charts)
  with a dedicated Postgres, then set `config.temporal.address`.
- **Object store** (§18.1): the Helm shape is multi-node (`config.multiNode=true`),
  so `file://` is refused at boot (A5) — an `s3://` bucket is required. Any
  S3-compatible endpoint works (S3, GCS, R2) via `config.objectStore.endpointUrl`.
- **Database**: any managed Postgres (+pgvector) via `externalDatabase.url` or the
  `TAMTREE_DATABASE_URL` key of the existing secret (the owner/migration role).
- **Runtime DB roles (SEC-C1)**: the api/worker connect as non-owner
  `NOBYPASSRLS` roles (`tamtree_app` / `tamtree_engine`) so Row-Level Security
  enforces tenant isolation — the api boot **refuses** a superuser runtime role
  in prod. Set `TAMTREE_DATABASE_URL_RUNTIME` + `TAMTREE_ENGINE_DATABASE_URL` in
  the existing secret (or `externalDatabase.runtimeUrl` / `.engineUrl`). The
  chart's `provision-roles` Job gives those roles a LOGIN after migrations; on
  BYO Postgres where the migration role can't `ALTER ROLE`, pre-create them
  `WITH LOGIN` instead.
- **Thread store (H1)**: the ai-worker's LangGraph checkpointer connects as
  `tamtree_threads`, which owns the `threads` schema (conversation state) and is
  reachable by no other role. Supply `TAMTREE_THREADS_DATABASE_URL` too.

## Security posture

- **SEC-D2**: every Tamtree pod runs `runAsNonRoot`, `readOnlyRootFilesystem`,
  `allowPrivilegeEscalation: false`, `capabilities.drop: [ALL]`, with writable
  `emptyDir` mounts for `/tmp` and the agent sandbox.
- **SEC-H3**: `ingress.tls.enabled` must be true whenever ingress is enabled —
  enforced by `values.schema.json` (install fails otherwise) and a template guard.
- **SEC-A3**: production secrets come from an operator-owned `existingSecret`.
- **SEC-C1**: runtime pods connect as non-owner `NOBYPASSRLS` roles so RLS is a
  real backstop; the `provision-roles` Job (hook-weight 1, after migrate) mints
  their logins.

`helm lint` + `helm template` render checks run in the suite
(`packages/server/tests/test_helm_chart.py`); the kind install + smoke is P10.4.
