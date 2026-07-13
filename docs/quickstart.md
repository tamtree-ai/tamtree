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
workers) plus two one-shot init jobs (`migrate` applies the database schema;
`temporal-namespaces` creates the two namespaces). Migrations run as a job —
never at app boot.

Open **http://localhost:8000**, register the first account, and you have a
workspace.

## Optional profiles

Additive Compose profiles turn on extra backends:

```sh
docker compose --profile local-ai up -d   # Ollama, pre-wired as a local model backend
docker compose --profile qdrant  up -d     # Qdrant as the vector store (else pgvector)
```

## Bring your own services

Point the `*_URL` environment variables at your own managed Postgres, Redis,
Temporal, or Qdrant and don't start the bundled service — see
[`deploy/docker/.env.example`](https://github.com/tamtree/tamtree/blob/main/deploy/docker/.env.example)
and the [self-host production guide](self-hosting.md).

## Scale out on one host

Split `tamtree all` into one container per role (the same shape as the Helm
Deployments):

```sh
docker compose -f docker-compose.yml -f docker-compose.scale.yml up -d
docker compose -f docker-compose.yml -f docker-compose.scale.yml \
  up -d --scale worker-runs=3          # scale one role independently
```

!!! note "Single host only"
    The Compose object store is a shared local volume (`file://`), which only
    works when every process can see the same disk. Multi-**node** deployment
    needs an S3-compatible object store — that's the [Helm path](self-hosting.md).
