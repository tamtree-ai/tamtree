# Compose secrets

The production overlay reads every credential from a file in this directory
instead of from the environment. That is the whole point: a value passed as
`TAMTREE_ROOT_KEY=…` is visible to anyone who can run `docker inspect`, and it
lands in shell history. A file leaves only a path there.

Docker mounts each file at `/run/secrets/<name>` inside the containers that
declare it, and the app's Settings loader reads it because the overlay sets
`TAMTREE_ROOT_KEY_FILE=/run/secrets/root_key` (see `settings.py`).

## Creating them

```sh
cd deploy/docker
./secrets/init.sh          # generates what can be generated, prompts for the rest
```

Or by hand — one value per file, no trailing spaces:

| File | Contents |
|---|---|
| `root_key.txt` | credential-encryption key. `openssl rand -base64 32` |
| `jwt_secret.txt` | session signing key. `openssl rand -base64 32` |
| `database_url.txt` | **owner** connection — migrations and `provision-roles` only |
| `database_url_runtime.txt` | api + webhook, as `tamtree_app` |
| `engine_database_url.txt` | worker, as `tamtree_engine` |
| `threads_database_url.txt` | ai-worker thread pool, as `tamtree_threads` |
| `minio_root_user.txt` | only with `--profile minio` |
| `minio_root_password.txt` | only with `--profile minio` |

A trailing newline is fine — the loader strips one. Interior whitespace is
preserved, so do not add any.

## Permissions

```sh
chmod 700 deploy/docker/secrets
chmod 644 deploy/docker/secrets/*.txt
```

The directory is what keeps other host users out. The files themselves must be
readable by the containers' own non-root users: Compose mounts them with their
host mode, so a 600 file owned by you cannot be read by the app on Linux.

Everything in here except this README and `init.sh` is gitignored. Check before
you commit anyway; the cost of being wrong once is a key rotation.

## Rotating

Replace the file and recreate the containers that read it:

```sh
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --force-recreate tamtree
```

Rotating `root_key.txt` is **not** just a file swap — existing credentials are
encrypted under the old key. Put the old value in `TAMTREE_ROOT_KEY_PREVIOUS`
and run `tamtree keys rotate-root` so stored credentials are re-wrapped, then
remove it.

## What is still in the environment

Non-secrets: `TAMTREE_ENV`, `TAMTREE_PUBLIC_URL`, `DOMAIN`, the memory limits.
Those are configuration, and seeing them in `docker inspect` costs nothing.

The bundled Postgres still takes `POSTGRES_PASSWORD` from the environment,
because the official image reads it there — the app's connection to it is what
this directory protects. On a deployment where that matters, use the image's own
`POSTGRES_PASSWORD_FILE`, or point at a managed database whose credentials never
touch this host.
