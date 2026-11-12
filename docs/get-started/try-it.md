# Try it on your computer

Start Tamtree on your own computer with Docker, then open the app in your browser.

!!! info "Before you start"
    For anyone who wants to try Tamtree. You need Docker with Compose version 2 (check with `docker compose version`) and Git. Takes about 5 minutes, plus the time the first start spends building the Tamtree image.

## What you get

Docker starts four containers on your computer:

```mermaid
flowchart LR
    B["Your browser<br/>localhost:8000"] --> T["tamtree<br/>(app, webhooks, workers)"]
    T --> P[("Postgres<br/>with pgvector")]
    T --> R[("Redis")]
    T --> Tm["Temporal"]
```

- Postgres holds your workspace data, and its pgvector add-on holds agent memory. Documents your agents search live in a store you connect (for example the `qdrant` profile below); Tamtree keeps no copy.
- Redis is a fast store the app uses for shared counters, such as the limit on sign-ups.
- Temporal keeps runs going when something restarts.
- The `tamtree` container runs the app, the address that receives webhooks, and the workers: the part of Tamtree that carries out runs.

Four short setup jobs also run once and stop: `temporal-schema` creates Temporal's databases, `temporal-namespaces` creates its two namespaces, `migrate` creates the database tables, and `provision-roles` gives the app and workers their own database logins.

## Steps

1. Download the Tamtree source code from [GitHub](https://github.com/tamtree/tamtree), go to its `deploy/docker` folder, and make your settings file:

    ```sh
    git clone https://github.com/tamtree/tamtree.git
    cd tamtree/deploy/docker
    cp .env.example .env
    ```

2. Add the two secrets Tamtree needs. This command makes two random values and adds them to `.env`:

    ```sh
    printf 'TAMTREE_ROOT_KEY=%s\nTAMTREE_JWT_SECRET=%s\n' \
      "$(openssl rand -base64 32)" "$(openssl rand -base64 32)" >> .env
    ```

3. Start everything:

    ```sh
    docker compose up -d      # app at http://localhost:8000
    ```

    The first time, Docker builds the Tamtree image from the source code. Later starts skip that.

4. Open [http://localhost:8000](http://localhost:8000) and register. The first account you register gets a new workspace.

## Check it worked

The app opens on the Dashboard after you register. If the page does not load, run `docker compose ps -a` in the same folder. In the STATUS column, `postgres`, `redis`, `temporal` and `tamtree` should show `Up`, and `temporal-namespaces`, `migrate` and `provision-roles` should show `Exited (0)`. A job with any other exit code has failed; `docker compose logs migrate` (or the job's name) shows why.

## Next

- [Your first workflow](first-workflow.md) builds and runs a small workflow, with no AI model needed.
- [Build a workflow by describing it](../user-guide/workflows/describe-it.md) shows how to let the Composer draw a workflow for you. It needs a [model profile](key-ideas.md#model-profile).
- The Templates page in the app installs a ready-made [template](key-ideas.md#template): a working workflow with the agents and skills it needs, as drafts you can change. You connect your own credentials and models when you install it.
- If you want to work from a terminal, [Using the CLI](../developer-guide/connect/cli.md) shows how to install the `tamtree` command and sign it in with `tamtree login http://localhost:8000`.

## Optional extras

Each of these commands turns on one extra service alongside the rest:

```sh
docker compose --profile local-ai up -d   # Ollama, pre-wired as a local model backend
docker compose --profile qdrant  up -d    # Qdrant, for knowledge bases (add a connection in Studio)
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
