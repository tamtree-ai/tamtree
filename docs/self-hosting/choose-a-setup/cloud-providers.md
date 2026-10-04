# Provisioning on a cloud provider

Two OpenTofu stacks take a fresh account to a running, TLS-terminated, backed-up
**single-server** Tamtree, and one provider gets a documented recipe instead.

| Provider | How | Why |
|---|---|---|
| **Hetzner** | `deploy/tofu/stacks/hetzner-single-vm` | Cheapest per GB of RAM, and RAM is what sizes this product |
| **DigitalOcean** | `deploy/tofu/stacks/do-single-vm` | Managed Postgres and Spaces in the same stack |
| **Fly.io** | [recipe below](#flyio-a-recipe-not-a-stack) | Its model does not fit the shape — see the reasoning |

**Past one server, see [Infrastructure as code](infrastructure-as-code.md)** — it covers
these two stacks alongside the managed-Kubernetes pair (`aws-eks`, `gcp-gke`),
plus state backends, upgrades and teardown for all four. [What it costs](../size-and-cost/costs.md)
prices all four, and is worth a look before picking a provider: the June 2026
Hetzner repricing made its **Arm** line roughly a third of the x86 price for the
same vCPU and RAM, which the image is now built for.

Read [deploy/tofu/README.md](https://github.com/checkolo/tamtree/blob/main/deploy/tofu/README.md)
before your first `apply`. The short version: **state holds every generated
secret in cleartext**, so encrypt it and keep the restic password somewhere else.

## Before you start

**Point DNS at the server before first boot**, or as soon after as you can.
Caddy requests a certificate on startup; if the name does not resolve yet, ACME
fails and Caddy retries with backoff. Nothing is broken, but the site is not up
until it succeeds. The Hetzner stack gives you the IP only *after* apply, so the
honest sequence is: apply → read `tofu output dns_records` → create the records →
wait. DigitalOcean's stack uses a reserved IP, which you can create and point DNS
at ahead of time.

**Neither stack manages DNS.** Both emit the records to create. Adding a DNS
provider for a two-line job means another credential, another provider version to
track, and an assumption about where your zone lives that is wrong for most
people.

## Hetzner

```sh
cd deploy/tofu/stacks/hetzner-single-vm
cp terraform.tfvars.example terraform.tfvars   # domain, email, ref, SSH key
export HCLOUD_TOKEN=...                        # not in the tfvars file
tofu init && tofu plan && tofu apply
```

Defaults to `cpx31` — 4 vCPU / 8 GB, the **team** band from
[sizing](../size-and-cost/sizing.md) — plus a 40 GB volume mounted at `/var/lib/docker` so
images, named volumes and the database do not share the root disk. The volume
carries `prevent_destroy`: rebuilding the server must not be the same action as
destroying the database.

Backups pair naturally with a Hetzner Storage Box over SFTP:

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

Two toggles the Hetzner stack does not have.

**`use_managed_pg`** replaces the Postgres container with a managed cluster.
Worth understanding before you flip it: **Temporal's two databases move with it**
— they cannot be split across instances on this tier, so the stack creates
`tamtree`, `temporal` and `temporal_visibility` on the one cluster and takes the
bundled Postgres out of the stack entirely. A database firewall restricts the
cluster to the droplet, and the connection runs over the VPC private host when
both are in the same region.

It costs more. What you get is a database someone else keeps alive, with
point-in-time recovery, which changes your disaster-recovery story from "restore
from restic" to "roll the cluster back". The backup sidecar still takes a
`pg_dump` as well — provider PITR and your own dump fail in different ways.

**`use_spaces_backup`** creates a private, versioned Spaces bucket and points
restic at it. Spaces keys are separate from the API token (API → Spaces Keys).

## Fly.io: a recipe, not a stack

Fly is deliberately **not** IaC'd here. Two reasons, both about fit rather than
quality:

- **The provider is thin and the platform moves.** Fly's own tooling is
  `flyctl` and `fly.toml`; the community Terraform provider trails the
  Machines API, which changes often. A stack that breaks every few months is
  worse than no stack.
- **The shape does not match.** These stacks provision *a server* and run
  Compose on it. Fly runs Machines with no Docker daemon of your own, so the
  Compose shape does not transfer — you would be deploying a different
  architecture that happens to share an image.

If you want Tamtree on Fly, run the all-in-one container and bring managed
backing services.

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

### Caveats, in the order they will bite you

**`auto_stop_machines` must be off.** Tamtree runs workers that poll Temporal
task queues. A stopped machine polls nothing, so scheduled flows and queued runs
simply do not execute — and nothing reports an error, because from the platform's
point of view everything is fine. This is the single biggest way to get a Fly
deployment that looks healthy and does no work.

**You must bring Temporal.** Neither Fly Postgres nor anything else on the
platform provides it. Temporal Cloud is the realistic option; self-hosting
Temporal on Fly means a second app and its own database, at which point the
single-VM tier is simpler and cheaper.

**Fly Postgres is not a managed database.** It is an app running Postgres in your
organisation, and keeping it alive is yours. Read Fly's own documentation on this
— they say so themselves. For anything you care about, point
`TAMTREE_DATABASE_URL` at a real managed provider.

**`file://` will not work.** The Helm and multi-node shapes refuse it (A5/§18.1),
and on Fly a machine's disk does not survive the machine. Use S3, R2, or Tigris
(Fly's own S3-compatible offering).

**Migrations need running by hand.** There is no pre-deploy hook equivalent to
the Compose `migrate` job in this shape:

```sh
fly ssh console -C "tamtree db upgrade"
fly ssh console -C "tamtree db provision-roles"
```

`provision-roles` runs **after** `migrate` and **before** the app serves
traffic — the production boot refuses a superuser runtime role, so an app that
starts first will not start at all.

**Backups are yours to arrange.** The backup sidecar is a Compose service and
does not exist in this shape. Your managed provider's PITR covers the database;
nothing covers the object store unless you configure bucket versioning or run
restic somewhere else.
