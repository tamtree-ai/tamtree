# Provisioning on a cloud provider

Take a fresh Hetzner or DigitalOcean account to a running Tamtree on one server, with HTTPS and backups, using a ready-made OpenTofu stack. Fly.io gets a written recipe instead.

!!! info "Before you start"
    For operators setting up a first production server. You need an account with the provider, an API token, a domain you can add DNS records to, and [OpenTofu](https://opentofu.org) installed. About 30 minutes, most of it waiting for DNS and the certificate.

## Pick a provider

| Provider | How | Why choose it |
|---|---|---|
| Hetzner | `deploy/tofu/stacks/hetzner-single-vm` | The lowest price per GB of memory, and memory is what decides the size of a Tamtree server |
| DigitalOcean | `deploy/tofu/stacks/do-single-vm` | Can add a managed Postgres database and Spaces storage in the same stack |
| Fly.io | [the recipe below](#flyio-a-recipe-not-a-stack) | Its platform does not fit the one-server shape; the recipe explains why |

Both stacks build one server running Docker Compose, the same setup as [Running on one server](one-server.md). Need more than one server? [Infrastructure as code](infrastructure-as-code.md) covers these two stacks next to the managed Kubernetes pair (`aws-eks`, `gcp-gke`), with state storage, upgrades and teardown for all four.

Check [What it costs](../size-and-cost/costs.md) before you pick. Hetzner changed its prices in June 2026, and its Arm servers now cost about a third of the x86 price for the same CPU and memory. The Tamtree image is built for Arm as well as x86.

!!! warning "The state file holds every secret in plain text"
    OpenTofu's state file contains every secret the stack generates. Encrypt it, and keep the restic backup password somewhere other than the state. Read [deploy/tofu/README.md](https://github.com/checkolo/tamtree/blob/main/deploy/tofu/README.md) before your first `apply`.

## Point DNS at the server early

Caddy, the web server in front of Tamtree, asks for an HTTPS certificate when it starts. If your domain does not point at the server yet, the request fails and Caddy keeps retrying, waiting a little longer each time. Nothing breaks, but the site stays down until a request succeeds.

Neither stack creates DNS records for you. Each prints the records to create, and you add them wherever your domain is managed.

- **Hetzner:** the server's IP address exists only after `apply`. Run `apply`, then `tofu output dns_records`, create the records, and wait.
- **DigitalOcean:** the stack uses a reserved IP address, which you can create and point DNS at before the server boots.

??? note "Why the stacks leave DNS to you"
    Managing DNS would mean one more credential, one more provider version to keep current, and a guess about where your domain lives that is wrong for most people. The job is two records, so the stacks print them.

## Hetzner

```sh
cd deploy/tofu/stacks/hetzner-single-vm
cp terraform.tfvars.example terraform.tfvars   # domain, email, ref, SSH key
export HCLOUD_TOKEN=...                        # not in the tfvars file
tofu init && tofu plan && tofu apply
```

The default server is a `cpx31`: 4 vCPU and 8 GB, the team size in [Sizing](../size-and-cost/sizing.md). The stack adds a 40 GB volume mounted at `/var/lib/docker`, so images, Docker volumes and the database do not share the root disk.

The volume is protected with `prevent_destroy`. Rebuilding the server therefore never deletes the database with it.

For backups, a Hetzner Storage Box reached over SFTP is the natural partner:

```hcl
enable_backup     = true
restic_repository = "sftp:u123456@u123456.your-storagebox.de:/tamtree"
```

## DigitalOcean

```sh
cd deploy/tofu/stacks/do-single-vm
cp terraform.tfvars.example terraform.tfvars
export DIGITALOCEAN_TOKEN=...
tofu init && tofu plan && tofu apply
```

This stack has two settings the Hetzner one does not.

### `use_managed_pg`: a managed database

This replaces the Postgres container with a DigitalOcean managed database cluster. Temporal's two databases move with it, because on this tier they cannot live on a separate instance. The stack creates `tamtree`, `temporal` and `temporal_visibility` on the one cluster and removes the bundled Postgres from the server.

A database firewall lets only your server reach the cluster. When both are in the same region, the connection uses the private network.

It costs more. In return the provider keeps the database running and offers point-in-time recovery, so after a disaster you roll the cluster back to a moment in time, where without it you would restore from a restic backup. The backup sidecar still takes its own `pg_dump` as well, because the provider's recovery and your own dump fail in different ways.

### `use_spaces_backup`: backups to Spaces

This creates a private Spaces bucket with versioning turned on and sends restic backups to it. Spaces keys are separate from the API token; create them in the DigitalOcean control panel under **API → Spaces Keys**.

## Fly.io: a recipe, not a stack

There is no OpenTofu stack for Fly, for two reasons:

- **The provider would keep breaking.** Fly's own tools are `flyctl` and `fly.toml`. The community Terraform provider lags behind Fly's Machines API, which changes often, and a stack that breaks every few months is worse than none.
- **The shape does not match.** The stacks build a server and run Docker Compose on it. Fly runs Machines without a Docker daemon of your own, so the Compose setup does not carry over.

To run Tamtree on Fly, run the all-in-one container and use managed services for everything it depends on:

```toml
# fly.toml
app = "tamtree"
primary_region = "fra"

[build]
  image = "ghcr.io/checkolo/tamtree:v0.1.0"

[env]
  TAMTREE_ENV = "prod"
  TAMTREE_MULTI_NODE = "false"
  TAMTREE_PUBLIC_URL = "https://tamtree.fly.dev"
  TAMTREE_OBJECT_STORE = "s3://tamtree-objects"

[http_service]
  internal_port = 8000
  force_https = true
  auto_stop_machines = false   # see the note below — this one matters
  auto_start_machines = true
  min_machines_running = 1

[[vm]]
  size = "shared-cpu-2x"
  memory = "4gb"               # the app idles at ~1.1 GiB before serving anything
```

```sh
fly secrets set \
  TAMTREE_ROOT_KEY="$(openssl rand -base64 32)" \
  TAMTREE_JWT_SECRET="$(openssl rand -base64 32)" \
  TAMTREE_DATABASE_URL="postgresql+asyncpg://..." \
  TAMTREE_DATABASE_URL_RUNTIME="postgresql+asyncpg://tamtree_app:..." \
  TAMTREE_ENGINE_DATABASE_URL="postgresql+asyncpg://tamtree_engine:..." \
  TAMTREE_THREADS_DATABASE_URL="postgresql+asyncpg://tamtree_threads:..." \
  AWS_ACCESS_KEY_ID="..." AWS_SECRET_ACCESS_KEY="..."
```

### What to watch for on Fly

These are in the order you are likely to meet them.

!!! warning "Turn `auto_stop_machines` off"
    Tamtree's workers wait for work from Temporal. A stopped machine receives nothing, so scheduled workflows and queued runs never start, and nothing reports an error, because to Fly everything looks fine. This is the most common way to end up with a Fly deployment that looks healthy and does no work.

**Bring your own Temporal.** Nothing on Fly provides it. Temporal Cloud is the practical choice. Running Temporal yourself on Fly means a second app with its own database, and at that point one server from the stacks above is simpler and cheaper.

**Fly Postgres is not a managed database.** It is an app running Postgres inside your Fly organisation, and keeping it alive is your job; Fly's own documentation says so. For anything you care about, point `TAMTREE_DATABASE_URL` at a managed provider.

**Use S3-compatible storage for files.** Tamtree refuses a `file://` object store on Kubernetes and in any multi-node setup. This recipe runs one node, but a Fly machine's disk does not outlive the machine. Use S3, Cloudflare R2, or Tigris (Fly's own S3-compatible storage).

**Run migrations by hand.** This setup has nothing like the Compose `migrate` job that runs before the app starts:

```sh
fly ssh console -C "tamtree db upgrade"
fly ssh console -C "tamtree db provision-roles"
```

Run `provision-roles` after `db upgrade` and before the app serves traffic. In production Tamtree refuses to start when its runtime database login is a superuser, so an app started before the roles exist does not start at all.

**Arrange backups yourself.** The backup sidecar is a Compose service, so it does not exist on Fly. Your managed database's point-in-time recovery covers the database. Nothing covers the object store unless you turn on bucket versioning or run restic somewhere else.

## Next

- [Backup and restore](../keep-it-running/backup-restore.md)
- [Infrastructure as code](infrastructure-as-code.md), for state storage, upgrades and teardown
