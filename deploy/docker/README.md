# Tamtree — Docker Compose deployment

Two Compose files live here:

| File | Purpose |
|---|---|
| `docker-compose.dev.yml` | **Infra-only** dev stack (postgres, redis, temporal, mailpit) — the app runs from source via `make dev` (D15 product loop). |
| `docker-compose.yml` | **Production** stack — the app runs from the built image. `docker compose up` = the 4-container base (D3/D14). |
| `docker-compose.scale.yml` | **Scale overlay** — splits the app into one container per role on a single host. |

## Base (flagship quickstart, < 5 min)

```sh
cd deploy/docker
cp .env.example .env
# generate the two required secrets (SEC-A3) into .env:
printf 'TAMTREE_ROOT_KEY=%s\nTAMTREE_JWT_SECRET=%s\n' \
  "$(openssl rand -base64 32)" "$(openssl rand -base64 32)" >> .env
docker compose up -d
```

Four long-running containers plus two one-shot init jobs:

- **postgres** (pgvector) · **redis** · **temporal** (auto-setup, own DB on the shared PG)
- **tamtree** — one container running **`tamtree all`**: a supervisor that runs the
  six D14 services as child processes (§4/§18.2) — `api` (:8000, REST + SSE +
  studio SPA), `webhook` (:8001), a **runs-namespace worker** (orchestrator +
  engine + ai workers, all queues), and a **tamtree-system worker** (KB ingest,
  eval fan-out, scans, the online-eval schedule). A crashed child is restarted
  with capped backoff; if one flaps the supervisor exits non-zero and Docker
  restarts the container.
- **migrate** (`tamtree db upgrade`), **provision-roles** (`tamtree db
  provision-roles`), and **temporal-namespaces** run once and exit — migrations
  never run at app boot (§18.2). `provision-roles` gives the non-owner runtime
  roles (`tamtree_app` / `tamtree_engine`) a LOGIN so the api/worker connect as
  them and Row-Level Security actually enforces tenant isolation (SEC-C1); the
  owner role is used only for migrations + first-boot bootstrap.

Studio: <http://localhost:8000>.

## Profiles (additive services)

```sh
docker compose --profile local-ai up -d   # + Ollama at :11434 (local model backend)
docker compose --profile qdrant up -d      # + Qdrant at :6333 (external vector store)
```

- **`local-ai`** — bundles Ollama. Add a model profile in the studio with
  provider `ollama` and base URL `http://ollama:11434`.
- **`qdrant`** — bundles Qdrant. Add a Qdrant vector-store connection in Studio
  with the URL `http://qdrant:6333`. Knowledge bases have no built-in store: each
  one names its own connection or provider.
- **`app-runtime`** — bundles the App Runtime agent (D16), so a Code step runs
  in a container of its own instead of a subprocess inside the worker. Set
  `TAMTREE_APP_RUNTIME_ENDPOINT=app-runtime:50051` in `.env`. The app image
  carries the gRPC client (`tamtree-kernel[runtime-client]`, requested by the root
  project) since 2026-08-31. Should it ever be missing, a Code step refuses with
  a message naming the extra — it never falls back to the worker's sandbox,
  which is the one outcome SEC-D3 forbids. ⛔ **While the publish chain is being
  rehearsed**, `tamtree-runtime-proto` is on TestPyPI rather than PyPI, and the
  root `pyproject.toml` pins that one package to it through an explicit index.
  Building this image needs no extra flags — uv reads the pin from the lock —
  but the dependency is not on PyPI yet.

For **AWS Bedrock**, add the worker's `AWS_*` credentials to the `x-app-env`
anchor in `docker-compose.yml` and create a `Bedrock (AWS)` model profile — see
[Using AWS Bedrock](../../docs/self-hosting/index.md#using-aws-bedrock).

**BYO-external:** point `TAMTREE_DATABASE_URL` / `TAMTREE_REDIS_URL` /
`TAMTREE_TEMPORAL_ADDRESS` at your own managed services
and simply don't start the bundled container (§18.1). For BYO Postgres also set
`TAMTREE_DATABASE_URL_RUNTIME` / `TAMTREE_ENGINE_DATABASE_URL` to non-owner roles
and run `tamtree db provision-roles` (or pre-create them `WITH LOGIN`) — SEC-C1.

## Scale (one container per role, single host)

```sh
docker compose -f docker-compose.yml -f docker-compose.scale.yml up -d
docker compose -f docker-compose.yml -f docker-compose.scale.yml up -d --scale worker-runs=3
```

The overlay disables the all-in-one and runs `api`, `webhook`, `worker-runs`,
and `worker-system` as separate containers of the same image — the shape Helm
uses for its per-service Deployments (P10.3). All roles share the `objects`
volume, so `file://` remains a valid object store on one host.

## Not yet supported (deferred)

- **Cross-host / multi-node scale** needs an **S3 object-store backend** and the
  `file://`-multi-node boot refusal (A5); the object store is `file://`-only
  today (`objectstore.py`). Multi-node is the Helm/K8s path (P10.3).
- **Chroma / OpenSearch** vector stores have no adapter yet — only pgvector
  (built-in) and Qdrant are wired.
