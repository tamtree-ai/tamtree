# Quickstart (Compose)

Bring up the full stack — Postgres (+pgvector), Redis, Temporal, and Tamtree —
in four containers with Docker Compose. Target: a running studio in under five
minutes.

## Prerequisites

- Docker with Compose v2 (`docker compose version`).

## Run it

```sh
cd deploy/docker
cp .env.example .env

# Generate the two required secrets (SEC-A3) into .env:
printf 'TAMTREE_ROOT_KEY=%s\nTAMTREE_JWT_SECRET=%s\n' \
  "$(openssl rand -base64 32)" "$(openssl rand -base64 32)" >> .env

docker compose up -d      # studio at http://localhost:8000
```

`docker compose up` starts four long-running containers (Postgres, Redis,
Temporal, and one `tamtree all` container that supervises the api + webhook +
workers) plus three one-shot init jobs: `temporal-namespaces` creates the two
namespaces, `migrate` applies the database schema, and `provision-roles` gives
the non-owner runtime roles a login so the api and workers connect as them.
Migrations run as a job — never at app boot.

Open **http://localhost:8000**, register the first account, and you have a
workspace.

## What to do next

- **Describe a workflow and let the composer build it** — the fastest path from
  nothing to a running flow. See [Building a workflow by describing
  it](../user-guide/workflows/describe-it.md).
- **Start from a template** — the templates catalog installs a working flow plus
  the agents, skills and model profiles it needs, as drafts you can edit.
- **Take the tour by hand** — [Agents](../user-guide/agents-and-ai/agents.md) for crews,
  [Triggers](../user-guide/starting/triggers.md) for what starts a run, [Shaping data between
  steps](../user-guide/workflows/data-between-steps.md) for the expression language, and [Stopping to ask a
  person](../user-guide/runs/approvals.md) for approvals.
- **Drive it from your terminal** — `tamtree login http://localhost:8000` and
  then the [CLI](../developer-guide/connect/cli.md).

## Optional profiles

Additive Compose profiles turn on extra backends:

```sh
docker compose --profile local-ai up -d   # Ollama, pre-wired as a local model backend
docker compose --profile qdrant  up -d    # Qdrant as the vector store (else pgvector)
docker compose --profile minio   up -d    # MinIO as an S3-compatible object store
```

## Bring your own services

Point the `*_URL` environment variables at your own managed Postgres, Redis,
Temporal, or Qdrant and don't start the bundled service — see
[`deploy/docker/.env.example`](https://github.com/tamtree/tamtree/blob/main/deploy/docker/.env.example)
and the [self-host production guide](../self-hosting/index.md).

## Scale out on one host

Split `tamtree all` into one container per role (the same shape as the Helm
Deployments):

```sh
docker compose -f docker-compose.yml -f docker-compose.scale.yml up -d
docker compose -f docker-compose.yml -f docker-compose.scale.yml \
  up -d --scale worker-runs=3          # scale one role independently
```

!!! note "Single host only"
    The default Compose object store is a shared local volume (`file://`), which
    only works when every process can see the same disk. Multi-**node**
    deployment needs an S3-compatible object store — either the `minio` profile
    above or a managed bucket, and in practice the
    [Helm path](../self-hosting/index.md).
