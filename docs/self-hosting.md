# Self-host production guide

Tamtree is Compose-first, Helm for production and scale. Compose gets you
running on one host in minutes; Kubernetes is the scale and SaaS path — never a
prerequisite.

**Where to go from here:** [Running on one server](ops/single-server.md) is the
shape most self-hosters want; [Sizing](ops/sizing.md) says what to buy and
[What it costs](ops/costs.md) says what it costs (a working team-band install
is ≈€13/month). If you would rather not click through a console,
[Infrastructure as code](ops/terraform.md) provisions any of it with one
`tofu apply`.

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
| Embeddings | your model profiles | `pip install "tamtree-server[fastembed]"` for on-machine embeddings |

### Embedding on the machine, with no API key (opt-in)

Every embedding model is normally a **model profile** — a provider, a model name
and an endpoint — configured in the UI. If you would rather nothing left the
machine, install the in-process provider:

```sh
pip install "tamtree-server[fastembed]"
```

It then appears in a knowledge base's Embedding model picker under "Built-in".
The trade is CPU time instead of per-token cost, and the first embed downloads
about 130 MB. Point the cache somewhere persistent if your workers are
ephemeral, or that download repeats on every boot:

```sh
TAMTREE_PLUGIN_TAMTREE_EMBEDDINGS_FASTEMBED_CACHE=/var/lib/tamtree/models
```

The doubled `TAMTREE_` is not a typo — a plugin's declared settings are
namespaced by its distribution name, which is how an operator can tell at a
glance which plugin a variable belongs to.

**Changing a knowledge base's embedding model invalidates its vectors.** They
were produced by a different model and mean nothing to this one, so Tamtree
refuses the mismatch rather than returning quiet nonsense: change the model,
then **Re-index**.

### Indexing files from a mounted folder (opt-in)

A knowledge base can index files from a folder on the server — but only from
folders you name. `TAMTREE_KB_VOLUME_ROOTS` is a colon-separated list of
absolute directories, the same shape as `PATH`:

```sh
TAMTREE_KB_VOLUME_ROOTS=/srv/knowledge:/mnt/handbooks
```

**Unset (the default), the source does not exist**: it is absent from the
extension inventory, so the studio never offers a "server folder" option and no
document can be created against one. Set it and the option appears — there is no
separate feature flag to keep in step.

Every path is resolved before anything is read (symlinks followed, `..`
normalized) and must land under one of the roots; anything else is refused. The
check is repeated for **every file the walk finds**, so a symlink planted inside
an allowed folder cannot reach outside it. Files that escape are skipped and
reported on the document rather than failing the sync. Mount the folder
read-only where you can — nothing here writes to it.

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

Bedrock is a first-class model provider. Every Bedrock model profile carries
**its workspace's own AWS access key**, stored in the encrypted credential
store — the same on a self-host as on pooled multi-tenant SaaS.

1. **Create an IAM user in the AWS account that should pay for the calls**,
   with `bedrock:InvokeModel` and `bedrock:InvokeModelWithResponseStream`, and
   an access key for it. Enable model access for the model in the Bedrock
   console.
2. **Create the model profile** in Studio → Models: provider *Bedrock (AWS)*,
   model = the exact Bedrock model id or cross-region inference profile (e.g.
   `us.anthropic.claude-sonnet-4-5-20250929-v1:0`), the access key ID and secret
   access key, and the region. A blank region means `us-east-1`, never the
   worker's `AWS_REGION`. Test connection makes one call with those keys.

> **No fallback to the worker's AWS identity.** A Bedrock profile with no key
> pair is refused when it is saved and again when it is called — Tamtree never
> lets LiteLLM sign with the worker's credential chain (`AWS_*` environment,
> instance profile, IRSA). Those credentials belong to the operator, so a
> fallback would run a workspace's model on the operator's account and bill.
> AWS credentials on the worker are still read for an `s3://` object store and
> for Cloud Function roles, never for Bedrock.
>
> The same holds for every provider. The api and worker **drop** the
> environment variables LiteLLM would otherwise fill a blank setting from
> (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY`, `OLLAMA_API_BASE`,
> `AWS_BEARER_TOKEN_BEDROCK` and the rest of `HOST_MODEL_ENV` in
> `packages/ai/tamtree_ai/models.py`) at startup and log which ones they
> ignored. Put a key on the model profile instead.

## Using OpenRouter

OpenRouter is a first-class model provider — one key reaching many vendors'
models. Like Bedrock it needs nothing on the worker: the key lives on the
model profile in the encrypted credential store, so it works on pooled
multi-tenant SaaS as well as self-host.

1. **Create the model profile** in Studio → Models: provider *OpenRouter*,
   model = the `vendor/model` id exactly as [openrouter.ai/models](https://openrouter.ai/models)
   lists it (e.g. `anthropic/claude-sonnet-4.5`, `openai/gpt-5`), key = a key
   from your OpenRouter dashboard. The `vendor/` prefix is the part people
   leave off; without it the call fails at OpenRouter, not at Tamtree.
2. **Leave the server address alone** — there is no field for it, and that is
   correct: `https://openrouter.ai/api/v1` is the endpoint and it is built in.
3. **Test connection** on the row. It runs a one-token completion on the AI
   worker with the stored key, so a green result means the whole wire path
   works, not just that the profile saved.

Everything downstream is unchanged, because profiles route by name: an
OpenRouter profile can be an agent's model, a cascade step, a judge, or a
model tier with no further setup.

> **Cost tracking.** LiteLLM's built-in price book covers the commonly routed
> `openrouter/…` models. A model it does not know reads as **0 spend** until
> you add a row for it in Studio → Models → Pricing. Check there first if a run
> that clearly cost money reports nothing.

### Attribution on OpenRouter's leaderboards

OpenRouter attributes traffic using two request headers, and LiteLLM fills them
with **its own** project by default (`HTTP-Referer: https://litellm.ai`,
`X-Title: liteLLM`) — so out of the box your usage credits litellm.ai publicly.
Tamtree's Compose stack sets them to Tamtree instead; point them at your own
site and app name with `OR_SITE_URL` / `OR_APP_NAME` on the workers:

```yaml
# deploy/docker/docker-compose.yml, the x-app-env anchor — or Helm `extraEnv`
OR_SITE_URL: https://your-site.example
OR_APP_NAME: Your App
```

These are attribution only; they change nothing about routing, and OpenRouter
accepts calls without them.

## Installing plugins

Tamtree has two extension tiers and they install completely differently. Getting
this distinction right saves most of the operator questions:

| | Declarative extension | Code plugin |
|---|---|---|
| Ships as | YAML inside a template package | a Python distribution (a wheel) |
| Installed by | a **workspace admin**, at runtime, through template import | **you**, at image-build time |
| Needs a restart | no | yes — discovery is boot-time |
| Needs you at all | no | yes |

**Declarative extensions need nothing from an operator.** They are data: they go
through the normal template import pipeline (secret-scanned, draft-installed,
slot-bound, promotion-gated) and become available in the workspace that imported
them. Nothing below applies to them.

**Code plugins are installed into the image, at build time.** This is the whole
posture, and it is deliberate: a plugin runs in-process with the kernel, so the
set of loadable code belongs to the artifact you review, sign and roll back —
not to the state of a running container. Tamtree therefore ships **no runtime
install or upload API** (SEC-G1), and the dev-only `TAMTREE_DEV_PLUGINS_DIR`
**refuses to boot under `TAMTREE_ENV=prod`** so that the allowlist can never be
bypassed by pointing it at arbitrary code.

Two steps, both required:

1. **Declare the plugin in the plugin set**, then render the build input and
   build the image. The desired state is data — an append-only revision written
   over the admin API — and `deploy/docker/third-party-plugins.txt` is
   *generated* from it rather than hand-edited:

   ```bash
   # An owner declares it (studio session; owner-only, self-host only):
   curl -X POST "$TAMTREE_URL/api/admin/plugin-set" \
     -H 'X-Tamtree-Client: studio' -H 'Content-Type: application/json' \
     --cookie "$SESSION" \
     -d '{"requirements":["acme-tamtree-confluence==1.2.0"],"note":"add confluence"}'

   # ...and the build input is rendered from what was declared:
   tamtree plugin export-requirements --out deploy/docker/third-party-plugins.txt
   ```

   Every line must be an exact pin (`name==version`); an unpinned line is refused
   with a 422, because the image you tested would not be the image you shipped
   and the set hash would mean nothing across builds. The file is a pip
   requirements file consumed by a dedicated Dockerfile stage, and is empty in a
   stock build. Writing a revision **installs nothing** — see *Updating plugins
   without downtime* for what turns a declaration into running code.

2. **Name it in `TAMTREE_PLUGINS_ALLOWED`** (comma-separated plugin manifest
   names). Installed-but-unlisted is refused at boot, by design: the allowlist is
   what makes the loadable set an explicit decision rather than a side effect of
   what happens to be in the venv.

   ```
   TAMTREE_PLUGINS_ALLOWED=acme-tamtree-confluence
   ```

   Leaving it empty means "every installed plugin is allowed" — acceptable for a
   single-operator self-host, but set it explicitly in anything shared.

At boot the registry validates each plugin's `tamtree-plugin.toml`: contract
semver against this build, declared kinds against the groups it registers into,
and declared permissions against what it calls. Any mismatch **refuses the boot
with a named reason** rather than degrading — a plugin that half-loads is worse
than one that does not load.

First-party optional integrations (for example the Qdrant vector store) are not
third-party plugins: they live in the repo's `plugins/` directory and are
published as extras of the server distribution — `pip install
tamtree-server[qdrant]`. They are still boot-time code, so the same restart rule
applies; what differs is that they are ours, versioned with the release.

> ⚠️ **Upgrading with Qdrant.** The Qdrant adapter used to be part of
> `tamtree-server`, so a plain install picked it up from `TAMTREE_QDRANT_URL`
> alone. It is now an extra: after upgrading, `pip install
> "tamtree-server[qdrant]"` and restart, or KBs pointed at `qdrant` will fail
> with a message naming the extra. Nothing about the adapter's behaviour or your
> stored data changed. pgvector, the default, is unaffected.

## Updating plugins without downtime

Boot-time loading is the right posture, but taken literally it makes every plugin
change an operator ceremony: edit a file, rebuild, redeploy, then hope every
process came back with the same thing. Three pieces remove the ceremony without
touching the posture. The honest framing, and the one worth remembering:

> **The process restarts; your service doesn't.**

**1. Declare.** The desired plugin set is an append-only table of pinned
requirement lines, written by an **owner** over the admin API:

```
GET  /api/admin/plugin-set            the current revision + recent history
POST /api/admin/plugin-set            append a revision
GET  /api/admin/plugin-set/rollout    which components are running it yet
```

Writing a revision **cannot cause code execution**, and that is exactly why the
API is safe to expose to a self-host admin: a revision is data. Code still
arrives only when an image is built from it — outside the running service,
precisely where SEC-G1 has always put it. The endpoints are refused outright on
the hosted multi-tenant profile: a tenant does not declare a shared image's
contents.

Refusals you will meet, each for a reason: an unpinned line (a set hash across
builds would mean nothing), a distribution missing from `TAMTREE_PLUGINS_ALLOWED`
(boot would refuse to load what you declared, so the rollout could never
converge), and a distribution declared twice.

**2. Recycle.** On Compose:

```bash
make plugins-recycle
```

which exports the declared set, rebuilds the image, recreates **only** the app
services (`--no-deps` — Postgres, Redis, Temporal and MinIO are deliberately left
alone; recreating them is where a rolling recycle becomes a restart of
everything), then waits for convergence. For the split shape, name the services:

```bash
make plugins-recycle \
  PLUGIN_COMPOSE="docker compose -f deploy/docker/docker-compose.scale.yml" \
  PLUGIN_SERVICES="api webhook worker-runs worker-system"
```

On Kubernetes there is no controller and there deliberately never was one — the
chart puts the set hash on every Tamtree Deployment's pod template, so a Helm
upgrade rolls each Deployment with Kubernetes' own drain-and-replace:

```bash
tamtree plugin export-requirements --out deploy/docker/third-party-plugins.txt
# ...your CI builds and pushes the image from that file, then:
helm upgrade tamtree deploy/helm/tamtree \
  --set image.tag=<new-tag> \
  --set plugins.setHash=<hash from GET /api/admin/plugin-set>
```

Automating those three steps is your CD pipeline's job (or a cron). Tamtree ships
no plugin controller: the loop is short, your pipeline already builds images, and
a controller would be a component to operate in exchange for a `helm upgrade`
you can write in one line. If demand proves otherwise that decision gets
revisited — it is a deferral, not a principle.

**3. Verify.** Convergence is proven, not assumed. Every component adds the hash
of its installed third-party distributions to the boot inventory it already
writes, and the rollout view compares those against the declared hash:

```bash
tamtree plugin rollout            # exits non-zero while any component differs
tamtree plugin rollout --wait     # ...and polls until they don't
```

A component whose hash differs keeps serving and **is never refused a boot** —
an old image can never match a set declared after it started, so refusing would
deadlock the very rollout that fixes it. Divergence is information, not an
outage. A component that has never reported reads as *not converged*, because no
evidence is not the same as agreement.

**Why in-flight runs survive.** Trust in this is the feature, so here is the
whole argument: Temporal activities are at-least-once with retries, so an
activity interrupted mid-flight is retried on the replacement worker; workflows
resume from history rather than from the top; the crew harness resumes from its
last durable checkpoint (§6.4.1) instead of re-running the segment; durable
timers (a Wait node) are held by Temporal, not by the worker process; and the API
sits behind the load balancer, so a rolling replace is invisible to callers. The
journey (`examples/packages/support-triage-suite/journey.sh`, step 10) asserts
both halves of the claim on every release: a run that was mid-flight across a
recycle completes **and** its step history shows it resumed rather than started
again, while the newly declared plugin appears in the inventory.

What this does **not** do: per-workspace self-service on a shared multi-tenant
deployment. Code plugins remain a self-host / verified-image mechanism; the
tenant-facing extension path is the declarative tier
([Cloud extensibility](package/cloud-extensibility.md)).

## Secrets & transport

- `TAMTREE_ROOT_KEY` (credential encryption) and `TAMTREE_JWT_SECRET` (sessions)
  are required in prod — boot refuses empty or short values (SEC-A3). Supply real
  values or an existing Secret; never commit them.
- Prefer TLS on every backing connection: `sslmode=require` for Postgres,
  `rediss://` for Redis, TLS/mTLS for Temporal. A prod boot logs a warning for
  any plaintext backing connection (it warns rather than refuses — private
  networks are legitimate).

### Keep secrets out of the environment

Anything passed as an environment variable is readable by anyone who can run
`docker inspect`, and it lands in shell history. On Compose that includes the
root key, the JWT secret, and three database URLs with passwords in them.

Every setting can instead be read from a file, by appending `_FILE` to the
variable name and pointing it at a path:

```sh
TAMTREE_ROOT_KEY_FILE=/run/secrets/root_key
```

The value is read at startup and a single trailing newline is stripped.
`*_FILE` wins over the direct variable if both are set, and an unreadable file
stops the boot rather than starting with an empty secret.

The production overlay wires this to Docker's own `secrets:`, so each value
exists only as a file inside the containers that need it:

```sh
cd deploy/docker
./secrets/init.sh                 # root key, JWT secret, per-role DB URLs
chmod 700 secrets && chmod 600 secrets/*.txt
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

`deploy/docker/secrets/` is gitignored apart from its README and that script.

To confirm it worked, look for what is no longer there:

```sh
docker inspect tamtree-tamtree-1 | grep ROOT_KEY
#   TAMTREE_ROOT_KEY=                              <- empty
#   TAMTREE_ROOT_KEY_FILE=/run/secrets/root_key
```

One gap to know about: the bundled Postgres container still takes
`POSTGRES_PASSWORD` from its environment, because that is where the official
image reads it. What these files protect is the application's connection to it.
Where the difference matters, use the image's own `POSTGRES_PASSWORD_FILE`, or a
managed database whose credentials never touch this host.

### Object storage beyond one host

The bundled shape keeps objects on a local volume, which is correct for a single
host and refused outright when `TAMTREE_MULTI_NODE=true`. For anything
multi-host, point Tamtree at an S3-compatible bucket — your provider's, or the
bundled MinIO:

```sh
docker compose --profile minio -f docker-compose.yml -f docker-compose.prod.yml up -d
```

then in `.env`:

```sh
TAMTREE_OBJECT_STORE=s3://tamtree
TAMTREE_S3_ENDPOINT_URL=http://minio:9000
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
```

Create the bucket once (`mc mb local/tamtree`). MinIO's credentials come from
the same `secrets/` directory, not from a default password in the compose file.
