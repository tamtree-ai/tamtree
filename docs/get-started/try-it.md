# Try it on your computer

Start Tamtree on your own computer with Docker, then open the app in your browser.

!!! info "Before you start"
    For anyone who wants to try Tamtree. You need Docker with Compose version 2 (check with `docker compose version`) and a copy of the Tamtree source code. About 5 minutes, plus the time the first start spends building the Tamtree image.

## What you get

Docker starts four containers on your computer:

```mermaid
flowchart LR
    B["Your browser<br/>localhost:8000"] --> T["tamtree<br/>(app, webhooks, workers)"]
    T --> P[("Postgres<br/>with pgvector")]
    T --> R[("Redis")]
    T --> Tm["Temporal"]
```

- Postgres holds your workspace data. Its pgvector add-on lets agents search documents.
- Redis is a fast store the app uses for shared counters, such as the limit on sign-ups.
- Temporal keeps runs going when something restarts.
- The `tamtree` container runs the app, the address that receives webhooks, and the workers that carry out runs.

Three short setup jobs also run once and stop. One creates Temporal's two namespaces, one creates the database tables, and one gives the app and workers their own database logins.

## Steps

1. Open a terminal in the `deploy/docker` folder of the Tamtree source code, and make your settings file:

    ```sh
    cd deploy/docker
    cp .env.example .env
    ```

2. Add the two secrets Tamtree needs. This command makes two random values and adds them to `.env`:

    ```sh
    printf 'TAMTREE_ROOT_KEY=%s\nTAMTREE_JWT_SECRET=%s\n' \
      "$(openssl rand -base64 32)" "$(openssl rand -base64 32)" >> .env
    ```

3. Start everything:

    ```sh
    docker compose up -d      # studio at http://localhost:8000
    ```

    The first time, Docker builds the Tamtree image from the source code. Later starts skip that.

4. Open **http://localhost:8000** and register. The first account you register gets a new workspace.

## Check it worked

The app opens on the Dashboard after you register. If the page does not load, run `docker compose ps -a` in the same folder. In the STATUS column, the four containers should show `Up`, and the three setup jobs `Exited (0)`. A setup job with any other exit code has failed; `docker compose logs <name>` shows why.

## Next

- [Your first workflow](first-workflow.md) builds and runs a small workflow, with no AI model needed.
- [Build a workflow by describing it](../user-guide/workflows/describe-it.md) shows how to let the Composer draw a workflow for you. It needs a [model profile](key-ideas.md#model-profile).
- The Templates page installs a working workflow, with the agents, skills and model profiles it needs, as drafts you can change.
- To work from your terminal, run `tamtree login http://localhost:8000`, then see [Using the CLI](../developer-guide/connect/cli.md).

## Optional extras

Each of these commands turns on one extra service alongside the rest:

```sh
docker compose --profile local-ai up -d   # Ollama, pre-wired as a local model backend
docker compose --profile qdrant  up -d    # Qdrant as the vector store (else pgvector)
docker compose --profile minio   up -d    # MinIO as an S3-compatible object store
```

- `local-ai` adds Ollama, which runs AI models on your own computer and is already set up as a model provider.
- `qdrant` stores document search data in Qdrant instead of Postgres.
- `minio` adds MinIO, a file store that works like Amazon S3.

## Use services you already run

If you already run Postgres, Redis, Temporal or Qdrant, set the matching `*_URL` value in `.env` to point at it, and do not start the bundled one. [`deploy/docker/.env.example`](https://github.com/tamtree/tamtree/blob/main/deploy/docker/.env.example) lists every setting, and the [Self-hosting guide](../self-hosting/index.md) covers production setups.

## Run more workers on one computer

By default one `tamtree` container does every job. To give each job its own container, the same layout the Kubernetes setup uses, add the scale file:

```sh
docker compose -f docker-compose.yml -f docker-compose.scale.yml up -d
docker compose -f docker-compose.yml -f docker-compose.scale.yml \
  up -d --scale worker-runs=3          # scale one role independently
```

!!! warning "One computer only"
    By default, Tamtree keeps run data in a folder on this computer's disk. That works only while every container shares the same disk. To spread Tamtree over several machines you need an S3-compatible file store: the `minio` extra above, or a cloud bucket. In practice, that means the [Kubernetes setup](../self-hosting/choose-a-setup/kubernetes.md).
