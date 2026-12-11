# Tamtree — Docker Compose deployment

> **Just trying Tamtree?** Use the release bundle from the
> [main README's Quick start](../../README.md#quick-start). It runs the
> published image `ghcr.io/tamtree-ai/tamtree`, with nothing to clone or build.

The Compose files here:

| File | Purpose |
|---|---|
| `docker-compose.dev.yml` | **Infra-only** dev stack (postgres, redis, temporal, mailpit) — the app runs from source via `make dev`. |
| `docker-compose.yml` | **Production** stack — the app runs from the Tamtree image. `docker compose up` = the 4-container base. |
| `docker-compose.prod.yml` | **Production overlay** — TLS through Caddy, secrets as files, limits, backups. Always used together with `docker-compose.yml`. |
| `docker-compose.scale.yml` | **Scale overlay** — splits the app into one container per role on a single host. |

**Which image runs.** In a git clone, `docker-compose.yml` builds the image
from source as `tamtree:local`, which takes several minutes on the first `up`.
To run a published release from a clone instead, add
`TAMTREE_IMAGE=ghcr.io/tamtree-ai/tamtree:<version>` to `.env`. The release
bundle already points at the published image for its version.

## Base (flagship quickstart, < 5 min)

```sh
cd deploy/docker
cp .env.example .env
# generate the two required secrets into .env:
printf 'TAMTREE_ROOT_KEY=%s\nTAMTREE_JWT_SECRET=%s\n' \
  "$(openssl rand -base64 32)" "$(openssl rand -base64 32)" >> .env
docker compose up -d
```

Four long-running containers plus four one-shot init jobs:

- **postgres** (pgvector) · **redis** · **temporal** (`temporalio/server`, its own
  two databases on the shared PG, fairness on for `tamtree-runs`)
- **tamtree** — one container running **`tamtree all`**: a supervisor that runs the
  six services as child processes — `api` (:8000, REST + SSE +
  studio SPA), `webhook` (:8001), a **runs-namespace worker** (orchestrator +
  engine + ai workers, all queues), and a **tamtree-system worker** (KB ingest,
  eval fan-out, scans, the online-eval schedule). A crashed child is restarted
  with capped backoff; if one flaps the supervisor exits non-zero and Docker
  restarts the container.
- **temporal-schema** (creates Temporal's databases and brings their schema up
  to the server's release), **temporal-namespaces**, **migrate** (`tamtree db
  upgrade`) and **provision-roles** (`tamtree db provision-roles`) run once and
  exit — migrations
  never run at app boot. `provision-roles` gives the non-owner runtime
  roles (`tamtree_app` / `tamtree_engine`) a LOGIN so the api/worker connect as
  them and Row-Level Security actually enforces tenant isolation; the
  owner role is used only for migrations + first-boot bootstrap.

Studio: <http://localhost:8000>.

## Profiles (additive services)

```sh
docker compose --profile local-ai up -d   # + Ollama at 127.0.0.1:11434 (local model backend)
docker compose --profile qdrant up -d      # + Qdrant at 127.0.0.1:6333 (external vector store)
```

Both bind to the host's loopback only: the app reaches them over the compose
network by service name, and Docker's published ports bypass host firewalls
such as UFW. Do not widen them to `0.0.0.0` — the bundled Qdrant has no API key.

- **`local-ai`** — bundles Ollama. Add a model profile in the studio with
  provider `ollama` and base URL `http://ollama:11434`.
- **`qdrant`** — bundles Qdrant. Add a Qdrant vector-store connection in Studio
  with the URL `http://qdrant:6333`. Knowledge bases have no built-in store: each
  one names its own connection or provider.
- **`app-runtime`** — bundles the App Runtime agent, so a Code step runs
  in a container of its own instead of a subprocess inside the worker. Set
  `TAMTREE_APP_RUNTIME_ENDPOINT=app-runtime:50051` in `.env`. The app image
  carries the gRPC client (`tamtree-kernel[runtime-client]`, requested by the root
  project) since 2026-08-31. Should it ever be missing, a Code step refuses with
  a message naming the extra — it never falls back to the worker's sandbox,
  which hosted mode forbids. ⛔ **While the publish chain is being
  rehearsed**, `tamtree-runtime-proto` is on TestPyPI rather than PyPI, and the
  root `pyproject.toml` pins that one package to it through an explicit index.
  Building this image needs no extra flags — uv reads the pin from the lock —
  but the dependency is not on PyPI yet.

For **AWS Bedrock**, add the worker's `AWS_*` credentials to the `x-app-env`
anchor in `docker-compose.yml` and create a `Bedrock (AWS)` model profile — see
[Using AWS Bedrock](https://docs.tamtree.io/self-hosting/#using-aws-bedrock).

**BYO-external:** point `TAMTREE_DATABASE_URL` / `TAMTREE_REDIS_URL` /
`TAMTREE_TEMPORAL_ADDRESS` at your own managed services
and simply don't start the bundled container. For BYO Postgres also set
`TAMTREE_DATABASE_URL_RUNTIME` / `TAMTREE_ENGINE_DATABASE_URL` to non-owner roles
and run `tamtree db provision-roles` (or pre-create them `WITH LOGIN`).

## Scale (one container per role, single host)

```sh
docker compose -f docker-compose.yml -f docker-compose.scale.yml up -d
docker compose -f docker-compose.yml -f docker-compose.scale.yml up -d --scale worker-runs=3
```

The overlay disables the all-in-one and runs `api`, `webhook`, `worker-runs`,
and `worker-system` as separate containers of the same image — the shape Helm
uses for its per-service Deployments. All roles share the `objects`
volume, so `file://` remains a valid object store on one host.

## Upgrading Temporal

`TEMPORAL_VERSION` (default `1.32.2`) picks the release for `temporal-schema`,
`temporal` and `temporal-namespaces` together. Temporal supports moving an
existing install **one minor version at a time**, and the server has to start on
each step. Before 1.30 the bundled server was `temporalio/auto-setup`; Temporal
retired that image after 1.29.7, and this layout replaces it on the same
databases. From 1.29.x:

```sh
# 0. Back up Temporal's two databases (the app's own DB is not touched).
docker compose exec -T postgres pg_dump -U tamtree -Fc temporal > temporal.dump
docker compose exec -T postgres pg_dump -U tamtree -Fc temporal_visibility > temporal_visibility.dump

# 1. One minor at a time. Each `up` runs temporal-schema first (it applies only
#    the schema versions the database has not seen), then waits for the server.
for v in 1.30.9 1.31.5 1.32.2; do
  TEMPORAL_VERSION=$v docker compose up -d --wait temporal
done
docker compose up temporal-namespaces
```

Running workflows survive this: the server is stopped and started on the same
history. Workers reconnect on their own. Pick a quiet moment anyway, since
nothing is dispatched while the server restarts (seconds per step).

## Quick setup from a release tag

To try a specific release locally, without touching your dev loop or any
other install, run it from its git tag:

```sh
make setup-compose TAG=v0.1.0                     # or: deploy/quick-setup/compose.sh v0.1.0
make setup-compose TAG=v0.1.0 ARGS="--profile local-ai"
make setup-ls                                           # every quick-setup stack, URL and status
make setup-down TAG=v0.1.0                        # stop it; volumes kept
make setup-down TAG=v0.1.0 ARGS=--purge           # stop it and delete its data
```

The script checks the tag out into its own worktree, builds `tamtree:<tag>`
from it (once: the build is skipped when the image already carries the tag's
commit; `--rebuild` forces it), and runs **that tag's own**
`deploy/docker/docker-compose.yml`, not the one on your branch.

**Isolation.** Each tag is its own stack, so several tags can run at once
beside `make dev` (:8000/:8001), the `tamtree-dev` infra and an install from
this directory:

- The tag becomes a slug: lowercased, `.` and `_` turned into `-`
  (`v0.1.0` → `v0-1-0`). The Compose project is `tt-<slug>`, so
  its containers, networks and volumes are all named after it.
- Each stack gets a block of 10 host ports, the first free one from 18000:
  +0 api and studio, +1 webhook ingress, +2 Qdrant, +3 Ollama. Qdrant and
  Ollama stay bound to `127.0.0.1`. The tag's hard-coded ports are replaced
  through a generated `ports: !override` file, and the script refuses to start
  if any service would still publish a port outside the block.
- Open the studio at `http://<slug>.localhost:<port>` (printed at the end).
  `*.localhost` resolves to your machine with no `/etc/hosts` edits, and
  because browsers scope cookies by host, signing in to one tag does not sign
  you out of another. `TAMTREE_PUBLIC_URL` is set to that address.

**State** lives in `~/.tamtree-quick-setup` (`TAMTREE_QUICK_STATE` moves it):
`worktrees/<tag>`, `compose/<slug>/env` (the generated `TAMTREE_ROOT_KEY` and
`TAMTREE_JWT_SECRET`, mode 600; add your own settings below the managed lines)
and `ports.tsv`, the port registry.

**Signing in.** On a new stack the script creates the first account through
the app's sign-up (`admin@tamtree.test`, with a generated password), keeps it
in the stack's `admin` file (mode 600) and prints it after every run, with the
`make setup-down` commands to stop and clean up. The `make dev` sign-in does
not exist here: release stacks run with `TAMTREE_ENV=prod`, where
`tamtree seed --dev` refuses to run.

**Re-running a tag upgrades its stack in place**: same secrets, same port, the
volumes kept, and `migrate` runs again. Moving a stack *back* to an older tag
is not supported. Start that tag as its own stack instead.

`down` acts only on `tt-<slug>`; nothing here prunes. The worktree and the
image are kept for the next run (`git worktree remove`, `docker image rm
tamtree:<tag>` to drop them).

## Not yet supported (deferred)

- **Cross-host / multi-node scale** needs an **S3 object-store backend** and the
  `file://`-multi-node boot refusal; the object store is `file://`-only
  today (`objectstore.py`). Multi-node is the Helm/ path.
- **Chroma / OpenSearch** vector stores have no adapter yet — only pgvector
  (built-in) and Qdrant are wired.
