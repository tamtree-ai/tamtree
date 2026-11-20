# Self-hosting

Run Tamtree on your own servers in production: choose a setup, connect your own databases and storage, install plugins, and keep secrets safe.

!!! info "Before you start"
    For operators who run Tamtree. You should have tried [Tamtree on your computer](../get-started/try-it.md) first. Takes about 20 minutes to read; the setup pages linked below take longer.

## What it is

Tamtree runs with Docker Compose first, and with Helm on Kubernetes when you need to grow. Compose gets you running on one machine in minutes. Kubernetes is the path for scale and for hosting Tamtree for others; you never need it to start.

Where to go from here:

- [Running on one server](choose-a-setup/one-server.md) is the setup most self-hosters want.
- [Sizing](size-and-cost/sizing.md) says what machine to get, and [What it costs](size-and-cost/costs.md) what it costs: a working install for a team is about €13 a month.
- [Infrastructure as code](choose-a-setup/infrastructure-as-code.md) builds the one-server setup on Hetzner or DigitalOcean with one `tofu apply`, if you would rather not click through a console.

```mermaid
flowchart TD
    Q{"How many machines?"} -- "one" --> O{"Need to scale one<br/>part on its own?"}
    O -- "no" --> A["All-in-one<br/>docker compose up"]
    O -- "yes" --> B["Split roles, one machine<br/>docker-compose.scale.yml"]
    Q -- "several" --> K["Kubernetes<br/>the Helm chart"]
```

## Setups

| Setup | Command | When |
|---|---|---|
| All-in-one | `docker compose up` (`tamtree all`) | one machine: trying it out, or a small production install |
| Split roles, one machine | the `docker-compose.scale.yml` overlay | scaling parts separately on one machine |
| Kubernetes | the [Helm chart](https://github.com/tamtree/tamtree/tree/main/deploy/helm) | several machines, autoscaling, hosting for others |

Every setup runs the same image; the command picks the role. Service boundaries, task queues and database permissions are the same in every setup, so moving between them is a change of configuration, not of design.

## Use your own databases and services

You can replace any bundled service with one you run or a managed one, by pointing an environment variable at it:

| Service | Bundled | Use your own with |
|---|---|---|
| Postgres (with pgvector) | a container | `TAMTREE_DATABASE_URL`: RDS, Cloud SQL, Neon, Supabase and others |
| Redis | a container | `TAMTREE_REDIS_URL` (use `rediss://` and AUTH for TLS) |
| Temporal | `auto-setup` (development) or the official Helm chart (production) | `TAMTREE_TEMPORAL_ADDRESS` |
| Object store | a `file://` volume (one machine only) | `TAMTREE_OBJECT_STORE=s3://…` and `TAMTREE_S3_ENDPOINT_URL` |
| Knowledge store | none: each knowledge base names its own | a vector-store connection (Qdrant, OpenSearch, …) or a knowledge provider, added in Studio |
| Embeddings | your model profiles | `pip install "tamtree-server[fastembed]"` for embeddings on the machine itself |

### Embeddings on the machine, with no API key (optional)

Each embedding model is normally a [model profile](../user-guide/models/add-a-model.md): a provider, a model name and an endpoint, set up in the app. If nothing should leave the machine, install the built-in provider:

```sh
pip install "tamtree-server[fastembed]"
```

It then appears under *Built-in* in a knowledge base's embedding model list. You pay in CPU time instead of per-token cost, and the first use downloads about 130 MB. If your workers are short-lived, point the cache somewhere that persists, or that download repeats every time one starts:

```sh
TAMTREE_PLUGIN_TAMTREE_EMBEDDINGS_FASTEMBED_CACHE=/var/lib/tamtree/models
```

The doubled `TAMTREE_` is intended: a plugin's settings start with its package name, so you can tell at a glance which plugin a variable belongs to.

Changing a knowledge base's embedding model makes its stored search data useless, because another model produced it. Tamtree refuses the mismatch instead of returning wrong results: change the model, then click **Re-index**.

### Index files from a folder on the server (optional)

A knowledge base can index files from a folder on the server, but only from folders you name. `TAMTREE_KB_VOLUME_ROOTS` is a colon-separated list of absolute folders, written like `PATH`:

```sh
TAMTREE_KB_VOLUME_ROOTS=/srv/knowledge:/mnt/handbooks
```

If it is not set (the default), the option does not exist: the app never offers a server folder, and no document can use one. Set it and the option appears; there is no separate switch to keep in step.

Tamtree resolves every path before reading anything (following symlinks and `..`), and it must end up inside one of the folders you named, or it is refused. It checks again for every file it finds, so a symlink planted inside an allowed folder cannot reach outside it. Files that fall outside are skipped and listed on the document, without failing the sync. Mount the folder read-only where you can; nothing writes to it.

### More than one machine: the object store

The `file://` object store only works when every process shares one disk. On more than one machine, set `TAMTREE_MULTI_NODE=true` and use an S3-compatible object store (`TAMTREE_OBJECT_STORE=s3://<bucket>`). With `TAMTREE_MULTI_NODE=true`, Tamtree refuses to start with a `file://` store, on purpose: a shared local folder cannot serve pods on different machines. Any S3-compatible service works, such as AWS S3, GCS, Cloudflare R2 or MinIO (set `TAMTREE_S3_ENDPOINT_URL`). Credentials come from the usual `AWS_*` variables. See also [Object storage beyond one machine](#object-storage-beyond-one-machine).

## Kubernetes (Helm)

The chart runs each role as its own Deployment, all from the one image, and KEDA scales the worker pools up and down with the backlog on their Temporal task queues. [`deploy/helm/README.md`](https://github.com/tamtree/tamtree/blob/main/deploy/helm/README.md) lists every value. In short:

```sh
# Demo (bundled infra):
helm install tt deploy/helm/tamtree \
  --set image.repository=<registry>/tamtree --set image.tag=0.1.0 \
  --set secrets.rootKey="$(openssl rand -base64 32)" \
  --set secrets.jwtSecret="$(openssl rand -base64 32)"
```

For production, turn the bundled services off (`postgresql.enabled=false`, `redis.enabled=false`, `temporal.enabled=false`, `minio.enabled=false`), point Tamtree at managed services, and supply secrets through a Secret you create first (`secrets.existingSecret`). Install KEDA across the cluster, or set `keda.enabled=false` for a fixed number of replicas.

The chart enforces the security settings: every Tamtree pod runs as non-root, with a read-only root filesystem and all capabilities dropped, and the ingress requires TLS.

[Running on Kubernetes](choose-a-setup/kubernetes.md) covers it step by step.

## Temporal: development and production

The bundled Temporal is one server process on the shared Postgres. On Compose it is `temporalio/server` (1.32.2) with a `temporal-schema` job that creates and upgrades its database schema; on Helm it is still the older `temporalio/auto-setup` demo container. Either is fine for Compose and for quick kind tests, but not for production. Compose's `deploy/docker/README.md` covers upgrading an existing install, one minor version at a time.

In production, run a real Temporal cluster:

- Use the [official Temporal Helm chart](https://github.com/temporalio/helm-charts), with its own Postgres or Cassandra. Temporal writes a lot of history and must be kept apart from the app's database. Temporal Cloud does not work yet: it requires mTLS or an API key, and Tamtree's Temporal client supports neither.
- Point `TAMTREE_TEMPORAL_ADDRESS` at its frontend service, and set `temporal.enabled=false` in the Helm values.
- The `temporal-namespaces` setup job creates the two namespaces, `tamtree-runs` and `tamtree-system`. Make sure they exist with the retention you want.

## AWS Bedrock

A Bedrock model signs in one of two ways. With access keys, it needs nothing on the server: the model profile holds its own workspace's key, on a self-hosted instance as on a shared hosted one. With an AWS role, the server needs an AWS identity that may assume the workspace's `tamtree-bedrock-*` role, the same identity Cloud Functions use: see [Cloud Functions: setting up Tamtree's AWS identity](advanced/cloud-functions-setup.md). [Using a model on AWS Bedrock](../user-guide/models/bedrock.md) goes step by step.

!!! warning "No fallback to the server's AWS identity, keys or region"
    A Bedrock profile with neither a key pair nor an AWS role connection is refused when it is saved and again when it is used. Tamtree never lets LiteLLM sign requests with the worker's own credentials (`AWS_*` variables, an instance profile, IRSA), and a blank region means `us-east-1`, never the worker's `AWS_REGION`. Those credentials belong to the operator, so falling back to them would run a workspace's model on the operator's account and bill. AWS credentials on the worker are still used for an `s3://` object store and to assume the roles users create for Cloud Functions and Bedrock, never to call Bedrock directly.

    The same applies to every provider. When they start, the API and worker remove the environment variables LiteLLM would otherwise use to fill a blank setting (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY`, `OLLAMA_API_BASE`, `AWS_BEARER_TOKEN_BEDROCK` and the rest of `HOST_MODEL_ENV` in `packages/ai/tamtree_ai/models.py`), and log which ones they ignored. Put the key on the model profile instead ([Adding and using a model](../user-guide/models/add-a-model.md)).

## OpenRouter

OpenRouter is a full model provider: one key reaches many vendors' models. Like Bedrock, it needs nothing on the worker. The key lives on the model profile, in the encrypted credential store, so it works on a shared hosted instance as well as a self-hosted one.

1. Create the model profile under **Models**: provider *OpenRouter*; model, the `vendor/model` id exactly as [openrouter.ai/models](https://openrouter.ai/models) lists it (such as `anthropic/claude-sonnet-4.5` or `openai/gpt-5`); and a key from your OpenRouter dashboard. People often leave off the `vendor/` part; without it the call fails at OpenRouter.
2. Leave the server address alone. There is no field for it, because `https://openrouter.ai/api/v1` is built in.
3. Click **Test connection**. It makes a one-token request from the AI worker with the stored key, so a pass means the whole path works, not just that the profile saved.

Nothing else changes, because profiles are used by name: an OpenRouter profile can be an agent's model, a step in a model collection, a judge or a model tier with no more setup.

!!! note "Cost tracking"
    LiteLLM's built-in price list covers the commonly used `openrouter/…` models. A model it does not know shows no spend until you add a price under **Settings → Model pricing** ([Model prices](../user-guide/models/model-prices.md)). Check there first if a run that clearly cost money reports nothing.

### Credit on OpenRouter's leaderboards

OpenRouter credits traffic using two request headers, and LiteLLM fills them with its own project by default (`HTTP-Referer: https://litellm.ai`, `X-Title: liteLLM`), so out of the box your usage publicly credits litellm.ai. Tamtree's Compose setup sets them to Tamtree instead. Set them to your own site and app name with `OR_SITE_URL` and `OR_APP_NAME` on the workers:

```yaml
# deploy/docker/docker-compose.yml, the x-app-env anchor — or Helm `extraEnv`
OR_SITE_URL: https://your-site.example
OR_APP_NAME: Your App
```

These only affect the credit. They change nothing about routing, and OpenRouter accepts calls without them.

## Installing plugins

Tamtree has two kinds of extension, and they install in completely different ways. Knowing which is which answers most operator questions:

| | Declarative extension | Code plugin |
|---|---|---|
| Ships as | YAML inside a template package | a Python package (a wheel) |
| Installed by | a workspace admin, while Tamtree runs, through template import | you, when you build the image |
| Needs a restart | no | yes: Tamtree loads plugins when it starts |
| Needs you at all | no | yes |

Declarative extensions need nothing from you. They are data: they go through the normal template import (secret scan, draft install, slots connected, evaluation check) and become available in the workspace that imported them. Nothing below applies to them.

Code plugins are installed into the image, when it is built. That is deliberate: a plugin runs inside Tamtree's own process, so the set of code that can load belongs to the image you review, sign and can roll back, not to the state of a running container. So Tamtree has no API for installing or uploading plugins while it runs, and the development-only `TAMTREE_DEV_PLUGINS_DIR` stops Tamtree starting when `TAMTREE_ENV=prod`, so the allowlist can never be bypassed by pointing it at other code.

Code plugins come from two places, and you add each kind differently:

- Tamtree's own plugins live in the repository's `plugins/` folder and ship as extras of the server package. They come from Tamtree and are versioned with each release.
- Third-party plugins are published by someone else, usually to PyPI, and you declare them in the plugin set.

Both load only when Tamtree starts, so adding either kind means a restart.

### Add one of Tamtree's own plugins

Each of Tamtree's own plugins is an extra of `tamtree-server`:

| Extra | Plugin (manifest name) | Adds | In the Docker image |
|---|---|---|---|
| `social` | `tamtree-social-publish` | [publishing steps](../user-guide/publishing/index.md) for YouTube, Facebook, Instagram and TikTok, with their credential types | yes |
| `minio` | `tamtree-connector-minio` | MinIO and S3-compatible steps, a knowledge source and a credential type | no |
| `qdrant` | `tamtree-vectorstore-qdrant` | the Qdrant vector store | no |
| `opensearch` | `tamtree-vectorstore-opensearch` | the OpenSearch vector store | no |
| `fastembed` | `tamtree-embeddings-fastembed` | [embeddings on the machine itself](#embeddings-on-the-machine-with-no-api-key-optional) | no |

How you add one depends on how you run Tamtree.

**Installed with pip.** Install the extra and restart Tamtree:

```sh
pip install "tamtree-server[minio]"
```

**The Docker image built from the repository.** The image installs the extras that the repository's root `pyproject.toml` asks for, and nothing else. To add one:

1. In the root `pyproject.toml`, add the extra to the `tamtree-server` line under `[project] dependencies`:

    ```toml
    "tamtree-server[social,minio]",
    ```

2. Run `uv lock` and commit the updated `uv.lock`.
3. In `deploy/docker/Dockerfile`, copy the plugin's folder next to the existing line for `tamtree-social-publish`, just before the second `uv sync`:

    ```dockerfile
    COPY plugins/tamtree-connector-minio plugins/tamtree-connector-minio
    ```

    The `pyproject.toml` of every folder under `plugins/` is already copied earlier, whether the image installs that plugin or not. `uv sync --frozen` fails without them.

4. If `TAMTREE_PLUGINS_ALLOWED` is set, add the plugin's manifest name to it (step 2 in [Add a third-party plugin](#add-a-third-party-plugin)).
5. Build the image and deploy it. On one server, that is the usual [upgrade](choose-a-setup/one-server.md).

### Add a third-party plugin

Two steps, both needed:

1. Declare the plugin in the plugin set, then write the build input and build the image. The plugin set is data, a list of revisions written through the admin API, and `deploy/docker/third-party-plugins.txt` is generated from it, never edited by hand:

    ```bash
    # An owner declares it (studio session; owner-only, self-host only):
    curl -X POST "$TAMTREE_URL/api/admin/plugin-set" \
      -H 'X-Tamtree-Client: studio' -H 'Content-Type: application/json' \
      --cookie "$SESSION" \
      -d '{"requirements":["acme-tamtree-confluence==1.2.0"],"note":"add confluence"}'

    # ...and the build input is rendered from what was declared:
    tamtree plugin export-requirements --out deploy/docker/third-party-plugins.txt
    ```

    Every line must be an exact version (`name==version`); a line without one is refused with `422`, because otherwise the image you tested might not be the image you ship, and the set's hash would mean nothing between builds. The file is a pip requirements file read by its own Dockerfile stage, and is empty in a standard build. Saving a revision installs nothing; [Updating plugins without downtime](#updating-plugins-without-downtime) covers what turns it into running code.

    Tamtree's own plugins do not go in the plugin set. They are not published to a package index, so a `name==version` line for one cannot be installed.

2. Name the plugin in `TAMTREE_PLUGINS_ALLOWED` (comma-separated manifest names). A plugin that is installed but not listed is refused when Tamtree starts. That is intended: the allowlist makes what can load a decision, not a side effect of what happens to be installed.

    ```
    TAMTREE_PLUGINS_ALLOWED=acme-tamtree-confluence
    ```

    Leaving it empty allows every installed plugin. That is acceptable on a self-hosted instance with one operator; set it explicitly anywhere shared. The allowlist covers Tamtree's own plugins too.

### Check it worked

When Tamtree starts, it checks each plugin's `tamtree-plugin.toml`: the contract version against this build, the declared kinds against the groups it registers into, and the declared permissions against what it calls. Any mismatch stops Tamtree starting, with the reason. A plugin that half loads would be worse than one that does not load.

Once it is running, the Installed tab of the app's Extensions page (`/extensions`) lists the plugins that add steps. To see every plugin the image loads, ask the registry inside the container:

```sh
docker compose exec -T tamtree /app/.venv/bin/python -c "
from tamtree_kernel import PluginRegistry
r = PluginRegistry(); r.discover(); print(sorted(r.plugins()))"
```

!!! warning "Knowledge bases need a store you connect"
    Tamtree keeps no knowledge content: no chunks, no vectors, no original files after indexing. Every knowledge base names where its knowledge lives, either a vector-store connection (for example Qdrant, via `pip install "tamtree-server[qdrant]"`) or a knowledge provider such as the core `http` provider. `TAMTREE_QDRANT_URL` is gone; add a Qdrant connection in Studio instead. pgvector stays in Postgres for agent memory only.

## Updating plugins without downtime

Loading plugins only at start-up is the right rule, but taken literally it turns every plugin change into a chore: edit a file, rebuild, redeploy, and hope every process came back with the same plugins. Three pieces remove the chore without changing the rule. Each process restarts; your service keeps serving.

```mermaid
flowchart LR
    D["1. Declare<br/>POST /api/admin/plugin-set"] --> R["2. Recycle<br/>make plugins-recycle<br/>or helm upgrade"]
    R --> V["3. Verify<br/>tamtree plugin rollout --wait"]
```

### 1. Declare

The plugin set is a list of revisions, each a list of exact-version requirement lines, written by an owner through the admin API:

```
GET  /api/admin/plugin-set            the current revision + recent history
POST /api/admin/plugin-set            append a revision
GET  /api/admin/plugin-set/rollout    which components are running it yet
```

Saving a revision cannot run any code, which is why it is safe to give a self-hosted admin this API: a revision is data. Code only arrives when an image is built from it, outside the running service. The endpoints are refused on hosted, shared Tamtree, where a customer does not decide what goes into a shared image.

You will meet these refusals, each for a reason:

- a line without an exact version, because the set's hash would mean nothing between builds;
- a package missing from `TAMTREE_PLUGINS_ALLOWED`, because Tamtree would refuse to load what you declared, so the rollout could never finish;
- a package declared twice.

### 2. Recycle

On Compose:

```bash
make plugins-recycle
```

This writes out the declared set, rebuilds the image, and recreates only the app services (`--no-deps`). Postgres, Redis, Temporal and MinIO are left alone on purpose; recreating them would restart everything. Then it waits until every component runs the new set. For the split-roles setup, name the services:

```bash
make plugins-recycle \
  PLUGIN_COMPOSE="docker compose -f deploy/docker/docker-compose.scale.yml" \
  PLUGIN_SERVICES="api webhook worker-runs worker-system"
```

Kubernetes needs no extra controller. The chart puts the set's hash on every Tamtree Deployment's pod template, so a Helm upgrade replaces each Deployment's pods with Kubernetes' own rolling update:

```bash
tamtree plugin export-requirements --out deploy/docker/third-party-plugins.txt
# ...your CI builds and pushes the image from that file, then:
helm upgrade tamtree deploy/helm/tamtree \
  --set image.tag=<new-tag> \
  --set plugins.setHash=<hash from GET /api/admin/plugin-set>
```

Automating those three steps is a job for your CD pipeline, or a cron job. Tamtree ships no plugin controller: the steps are short, your pipeline already builds images, and a controller would be one more thing to run, in exchange for a one-line `helm upgrade`. That decision can be revisited if there is demand.

### 3. Verify

Tamtree checks that every component runs the new set, instead of assuming it. Each component adds a hash of its installed third-party packages to the inventory it writes at start-up, and the rollout view compares that with the declared hash:

```bash
tamtree plugin rollout            # exits non-zero while any component differs
tamtree plugin rollout --wait     # ...and polls until they don't
```

A component with a different hash keeps serving, and is never refused at start-up: an old image can never match a set declared after it started, so refusing it would block the very rollout that fixes it. A difference is information, not an outage. A component that has never reported counts as not yet updated, because no evidence is not agreement.

### Why runs in progress survive

- Temporal activities are retried, so an activity interrupted part-way is retried on the replacement worker.
- Workflows resume from their history, not from the start.
- The crew harness resumes from its last saved checkpoint, without re-running that segment.
- Timers, such as a Wait step's, are held by Temporal, not by the worker process.
- The API sits behind the load balancer, so replacing its pods one by one is invisible to callers.

The worked example's `journey.sh` (step 10, in `examples/packages/support-triage-suite/`) checks this on every release: a run that was in progress across a recycle finishes, its step history shows it resumed instead of starting again, and the newly declared plugin appears in the inventory.

This does not give each workspace its own plugins on a shared, multi-customer deployment. Code plugins remain a feature of self-hosted instances and verified images; customers there extend Tamtree with declarative extensions ([What runs where](../developer-guide/package/what-runs-where.md)).

## Secrets and connections

- `TAMTREE_ROOT_KEY` (encrypts credentials) and `TAMTREE_JWT_SECRET` (signs sessions) are required in production; Tamtree refuses to start with empty or short values. Supply real values or an existing Secret, and never commit them.
- Use TLS on every connection to a backing service: `sslmode=require` for Postgres, `rediss://` for Redis, TLS or mTLS for Temporal. In production, Tamtree logs a warning for any plain-text connection. It warns instead of refusing, because private networks are a legitimate choice.

### Keep secrets out of environment variables

Anyone who can run `docker inspect` can read environment variables, and they end up in shell history. On Compose, that includes the root key, the JWT secret, and three database addresses with passwords in them.

Every setting can be read from a file instead: add `_FILE` to the variable's name and give a path:

```sh
TAMTREE_ROOT_KEY_FILE=/run/secrets/root_key
```

Tamtree reads the value when it starts and removes one trailing newline. If both are set, `*_FILE` wins over the plain variable, and an unreadable file stops Tamtree starting instead of starting with an empty secret.

The production overlay connects this to Docker's own `secrets:`, so each value only exists as a file inside the containers that need it:

```sh
cd deploy/docker
./secrets/init.sh                 # root key, JWT secret, per-role DB URLs
chmod 700 secrets && chmod 600 secrets/*.txt
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

Git ignores everything in `deploy/docker/secrets/` except its README and that script.

To check it worked, look for what is no longer there:

```sh
docker inspect tamtree-tamtree-1 | grep ROOT_KEY
#   TAMTREE_ROOT_KEY=                              <- empty
#   TAMTREE_ROOT_KEY_FILE=/run/secrets/root_key
```

One gap: the bundled Postgres container still takes `POSTGRES_PASSWORD` from its environment, because that is where the official image reads it. The files protect the application's connection to it. Where that matters, use the image's own `POSTGRES_PASSWORD_FILE`, or a managed database whose credentials never touch this machine.

### Object storage beyond one machine

The bundled setup keeps stored data on a local volume. That is right for one machine, and refused when `TAMTREE_MULTI_NODE=true`. For more than one machine, point Tamtree at an S3-compatible bucket: your provider's, or the bundled MinIO:

```sh
docker compose --profile minio -f docker-compose.yml -f docker-compose.prod.yml up -d
```

Then, in `.env`:

```sh
TAMTREE_OBJECT_STORE=s3://tamtree
TAMTREE_S3_ENDPOINT_URL=http://minio:9000
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
```

Create the bucket once (`mc mb local/tamtree`). MinIO's credentials come from the same `secrets/` folder, not from a default password in the compose file.

A server that already has runs and assets needs its existing files copied before the switch. [Moving stored files to S3](keep-it-running/move-files-to-s3.md) has the steps for an AWS S3 bucket.

## Next

- [Choose a setup](choose-a-setup/index.md) for step-by-step guides.
- [Keep it running](keep-it-running/index.md) for backups, monitoring and tracing.
- [Environment variables](../reference/env-vars.md) lists every setting.
