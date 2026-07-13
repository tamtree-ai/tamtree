# Self-host production guide

Tamtree is Compose-first, Helm for production and scale. Compose gets you
running on one host in minutes; Kubernetes is the scale and SaaS path — never a
prerequisite.

## Deployment shapes

| Shape | Command | When |
|---|---|---|
| All-in-one | `docker compose up` (`tamtree all`) | single host, evaluation, small prod |
| Split roles, one host | `docker-compose.scale.yml` overlay | scale roles independently on one host |
| Kubernetes | the [Helm chart](https://github.com/tamtree/tamtree/tree/main/deploy/helm) | multi-node, autoscaling, SaaS |

Every shape runs the **same image**; the role is selected by command (§18.2).
Service boundaries, task-queue assignments, and database grants are identical
across shapes — moving between them is configuration, not architecture.

## Backing services (bring-your-own)

Any bundled service can be swapped for a managed one by pointing an environment
variable at your endpoint:

| Service | Bundled | Managed via |
|---|---|---|
| Postgres (+pgvector) | container | `TAMTREE_DATABASE_URL` — RDS, Cloud SQL, Neon, Supabase, … |
| Redis | container | `TAMTREE_REDIS_URL` (use `rediss://` + AUTH for TLS) |
| Temporal | `auto-setup` (dev) / official Helm chart (prod) | `TAMTREE_TEMPORAL_ADDRESS` |
| Object store | `file://` volume (single-node) | `TAMTREE_OBJECT_STORE=s3://…` + `TAMTREE_S3_ENDPOINT_URL` |
| Vector store | pgvector | `TAMTREE_QDRANT_URL` |

### Object store and multi-node (important)

The `file://` object store only works when every process shares one disk. In any
**multi-node** deployment set `TAMTREE_MULTI_NODE=true` and configure an
S3-compatible object store (`TAMTREE_OBJECT_STORE=s3://<bucket>`). With
`TAMTREE_MULTI_NODE=true`, a `file://` object store is **refused at boot** — this
is deliberate (a shared local volume cannot back pods on different nodes). Any
S3-compatible endpoint works: AWS S3, GCS, Cloudflare R2, or MinIO (set
`TAMTREE_S3_ENDPOINT_URL`); credentials come from the standard `AWS_*`
environment.

## Kubernetes (Helm)

The chart deploys the app tier as one Deployment per role from the single image,
with KEDA autoscaling worker pools on Temporal task-queue backlog. See
[`deploy/helm/README.md`](https://github.com/tamtree/tamtree/blob/main/deploy/helm/README.md)
for the full values reference. In short:

```sh
# Demo (bundled infra):
helm install tt deploy/helm/tamtree \
  --set image.repository=<registry>/tamtree --set image.tag=0.1.0 \
  --set secrets.rootKey="$(openssl rand -base64 32)" \
  --set secrets.jwtSecret="$(openssl rand -base64 32)"
```

For production: turn the bundled infra **off** (`postgresql.enabled=false`,
`redis.enabled=false`, `temporal.enabled=false`, `minio.enabled=false`), point
at managed services, and supply secrets via a pre-created Secret
(`secrets.existingSecret`). KEDA must be installed cluster-wide, or set
`keda.enabled=false` for static replicas.

Security posture is enforced by the chart: every Tamtree pod runs
`runAsNonRoot` + `readOnlyRootFilesystem` + dropped capabilities (SEC-D2), and
TLS is required at ingress (SEC-H3).

## The Temporal dev-vs-prod boundary (§15)

The bundled `temporalio/auto-setup` container is a **development convenience** —
a single process that self-provisions its schema. It is fine for Compose and for
kind smoke tests, **not** for production.

For production, run a real Temporal cluster:

- Use the [official Temporal Helm chart](https://github.com/temporalio/helm-charts)
  (or Temporal Cloud) with a **dedicated Postgres/Cassandra** — Temporal's
  history is write-heavy and must be isolated from the app OLTP database.
- Point `TAMTREE_TEMPORAL_ADDRESS` at its frontend service and set
  `temporal.enabled=false` in the Helm values.
- The two namespaces (`tamtree-runs`, `tamtree-system`) are created by the
  `temporal-namespaces` init job; ensure they exist with your retention policy.

## Using AWS Bedrock

Bedrock is a first-class model provider. On a self-host / single-tenant /
dedicated deployment, the AI worker authenticates to Bedrock with **one AWS
identity** shared by the whole install.

1. **Create the model profile** in Studio → Models: provider *Bedrock (AWS)*,
   model = the exact Bedrock model id or cross-region inference profile (e.g.
   `us.anthropic.claude-sonnet-4-5-20250929-v1:0`). Region is optional if
   `AWS_REGION` is set on the worker. Enable model access for that model in the
   Bedrock console first.
2. **Put the AWS credentials on the worker** (the `tamtree all` container, or
   the split `worker-runs`), not on `api`:
   - **Kubernetes (preferred):** an IAM role via instance profile / IRSA on the
     worker ServiceAccount
     ([`serviceaccount.yaml`](https://github.com/tamtree/tamtree/blob/main/deploy/helm/tamtree/templates/serviceaccount.yaml)).
     The chart also already injects `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`
     from its Secret into every worker via `envFrom`, so if you populate those
     for S3 they cover Bedrock too — provided the IAM principal holds
     `bedrock:InvokeModel` and `bedrock:InvokeModelWithResponseStream`.
   - **Compose:** add the `AWS_*` vars to the shared `x-app-env` anchor in
     `deploy/docker/docker-compose.yml` (the Compose `.env` is
     substitution-only — it is not injected into containers, so the anchor is
     the place to add them).

> **Tenancy constraint.** Worker-level AWS credentials are a single operator
> identity shared by every workspace — appropriate for self-host,
> single-tenant, or dedicated-tier deployments only. Pooled multi-tenant SaaS
> requires **per-workspace** AWS credentials, attached to the model profile in
> the encrypted credential store.

## Secrets & transport

- `TAMTREE_ROOT_KEY` (credential encryption) and `TAMTREE_JWT_SECRET` (sessions)
  are required in prod — boot refuses empty or short values (SEC-A3). Supply real
  values or an existing Secret; never commit them.
- Prefer TLS on every backing connection: `sslmode=require` for Postgres,
  `rediss://` for Redis, TLS/mTLS for Temporal. A prod boot logs a warning for
  any plaintext backing connection (it warns rather than refuses — private
  networks are legitimate).
