# Infrastructure as code

Four OpenTofu stacks take a fresh cloud account to a running Tamtree. Two build
a single server; two build a managed Kubernetes cluster with managed backing
services.

| Stack | Tier | Backing services |
|---|---|---|
| [`hetzner-single-vm`](#hetzner-single-vm) | One VM, Compose | All bundled |
| [`do-single-vm`](#do-single-vm) | One VM, Compose | Optional managed Postgres, optional Spaces |
| [`aws-eks`](#aws-eks) | Kubernetes | RDS, ElastiCache, S3 |
| [`gcp-gke`](#gcp-gke) | Kubernetes | Cloud SQL, Memorystore, GCS |

Which tier you want is a sizing question, not a taste one —
[sizing.md](../size-and-cost/sizing.md) has the bands. The short version: one server carries a
team comfortably, and the Kubernetes tier starts paying for itself when you need
more than one machine's worth of workers or cannot tolerate a single host being
a single point of failure.

## OpenTofu, not Terraform

The choice is forced rather than aesthetic. Terraform ≥ 1.6 is **BUSL-1.1**,
which §18.3 names as forbidden and the licence audit fails on by marker;
Terraform ≤ 1.5.7 is MPL-2.0 but end of life, so no security patches.
**OpenTofu** is MPL-2.0, maintained, and a drop-in for the HCL here.

Every module declares `required_version >= 1.5`, so Terraform 1.5.x also runs
these stacks if that is what you already have. We test with OpenTofu.
[`deploy/tofu/README.md`](https://github.com/checkolo/tamtree/blob/main/deploy/tofu/README.md)
records the full reasoning, including the §18.3 clarification that made
OpenTofu's own MPL-2.0 acceptable — it governs linked dependencies, not
standalone tools an operator installs.

## Before anything else: state holds every secret

The stacks **generate** the root key, the JWT secret, the database role
passwords, the object-store credentials and the restic password, so a working
install needs no secret material in your `.tfvars`. Generated or supplied, all
of it lands in **state, in cleartext**.

So:

- **Never commit `terraform.tfstate`.** `.gitignore` covers it; do not work
  around that.
- **Encrypt state at rest** — OpenTofu has built-in state encryption
  (`terraform { encryption { … } }`), or use a backend that encrypts.
- **Treat the state file like a password vault**, because that is what it is,
  and decide deliberately who can read the backend. Read access to state is
  read access to every credential the deployment has.
- **Save the root key somewhere else as well**: `tofu output -raw root_key`.
  Without it, a restored backup's stored credentials are unreadable. The same
  goes for the restic password on the single-VM stacks.

The single-VM stacks have a second exposure worth knowing: secrets reach the
server as **cloud-init user-data**, which most providers keep retrievable from
the instance metadata service for the life of the server. Anything that can
reach `169.254.169.254` from that box can read your root key. If that is not
acceptable, use the Kubernetes tier with a real secret manager and
`secrets.existingSecret`.

## Authentication: never in a tfvars file

No stack takes a credential as a variable you are expected to fill in. Each uses
whatever your CLI already has:

```sh
# Hetzner
export HCLOUD_TOKEN=...

# DigitalOcean
export DIGITALOCEAN_TOKEN=...

# AWS — an SSO profile, an assumed role, an instance profile
export AWS_PROFILE=my-profile
aws sso login --profile my-profile

# GCP — no service-account key file needed
gcloud auth application-default login
```

A token in a file is a token in a backup, in a screen share, and eventually in a
repository. `.gitignore` excludes `*.tfvars` for that reason, with
`*.tfvars.example` as the tracked exception.

---

## `hetzner-single-vm`

```sh
cd deploy/tofu/stacks/hetzner-single-vm
cp terraform.tfvars.example terraform.tfvars   # domain, email, ref, SSH key
export HCLOUD_TOKEN=...
tofu init && tofu plan && tofu apply
```

**Creates:** a `cpx31` server (4 vCPU / 8 GB — the *team* band), a 40 GB volume
mounted at `/var/lib/docker` so images and the database do not share the root
disk, a cloud firewall, and a first boot that clones the repo, generates every
secret, and brings up the production Compose stack behind Caddy.

The volume carries `prevent_destroy`: rebuilding the server must not be the same
action as destroying the database.

**DNS is yours.** The stack emits the records to create and does not manage
them. Point DNS at the server as soon as you have the IP — Caddy requests a
certificate on startup, and until the name resolves it retries with backoff.

## `do-single-vm`

```sh
cd deploy/tofu/stacks/do-single-vm
cp terraform.tfvars.example terraform.tfvars
export DIGITALOCEAN_TOKEN=...
tofu init && tofu plan && tofu apply
```

Same shape, plus two toggles the Hetzner stack does not have.

**`use_managed_pg`** replaces the Postgres container with a managed cluster —
and takes **Temporal's two databases with it**, because they cannot be split
across instances on this tier. The bundled Postgres leaves the stack entirely.

**`use_spaces_backup`** creates a private, versioned Spaces bucket and points
restic at it. Spaces keys are separate from the API token (API → Spaces Keys).

It uses a **reserved IP**, which you can create and point DNS at ahead of time —
unlike Hetzner, where the address only exists after apply.

## `aws-eks`

```sh
cd deploy/tofu/stacks/aws-eks
cp terraform.tfvars.example terraform.tfvars   # domain at minimum
export AWS_PROFILE=my-profile
tofu init && tofu plan && tofu apply
```

**Creates:** a VPC across 2 AZs with one NAT gateway and an S3 gateway endpoint,
an EKS cluster with one **Graviton (arm64)** managed node group, RDS PostgreSQL
16, ElastiCache Redis, a private S3 bucket, ingress-nginx behind an NLB, KEDA,
and the chart from GHCR. cert-manager and external-dns are opt-in.

**The object store uses no credential at all.** The app assumes an IAM role
through the cluster's OIDC provider (IRSA), bound to exactly one Kubernetes
ServiceAccount. There is no access key to leak or rotate.

## `gcp-gke`

```sh
gcloud services enable container.googleapis.com sqladmin.googleapis.com \
  redis.googleapis.com servicenetworking.googleapis.com \
  iam.googleapis.com storage.googleapis.com

cd deploy/tofu/stacks/gcp-gke
cp terraform.tfvars.example terraform.tfvars   # project_id and domain
gcloud auth application-default login
tofu init && tofu plan && tofu apply
```

**Creates:** a VPC with pod/service secondary ranges and Cloud NAT, a GKE
cluster (zonal by default) with private nodes and Workload Identity, Cloud SQL
PostgreSQL 16 on a private IP, Memorystore Redis, a GCS bucket, ingress-nginx,
KEDA, and the chart.

**Zonal by default is a cost decision.** GKE's cluster fee is $0.10/hour flat
whatever the topology, but its free tier — $74.40/month in credits per billing
account — applies to **zonal and Autopilot clusters only**. A regional cluster
pays the full ~$73/month that a first zonal cluster does not, *and* multiplies
`node_count` by the region's zone count. [costs.md](../size-and-cost/costs.md) prices both.

**The object store here does use a key, and that is not an inconsistency.**
Tamtree's object store speaks S3 — `boto3` is the only client in the tree — so
GCS is reached over its S3-compatible XML API, which authenticates with HMAC
keys. Workload Identity issues OAuth tokens that boto3 cannot present. The stack
creates one HMAC key scoped to a single bucket and says so in its outputs.
Workload Identity is still enabled and bound, because everything else you add
later will want it and turning it on afterwards means recreating node pools.
[deployment-review.md §31](../../contributing/ship-it/deployment-review.md) has the full account.

### The two-step first apply

Both Kubernetes stacks build a cluster **and** install into it, so the Kubernetes
and Helm providers are configured from the cluster's own outputs — which are
unknown on a first apply. If OpenTofu refuses with an unknown-provider-
configuration error:

```sh
tofu apply -target=module.eks                    # aws-eks
tofu apply -target=google_container_cluster.this # gcp-gke
tofu apply
```

This is a known shape of the problem rather than a bug in these stacks. It is
also why `deploy_app` exists: set it false to build infrastructure only, which
is what you want if Argo CD or Flux owns your workloads.

## Temporal

Both Kubernetes stacks take a `temporal_mode`:

| Mode | What runs | Use it for |
|---|---|---|
| `self_hosted` *(default)* | The official Temporal chart, state on the stack's managed Postgres | Everything real |
| `bundled` | The application chart's single-container auto-setup | An afternoon's evaluation |
| `cloud` | **Refused at plan time** | Nothing, yet |

**Why `cloud` is refused.** Temporal Cloud requires mTLS or an API key on every
client connection. The application's Temporal client accepts neither — it
connects with an address, a namespace and a data converter, and no setting
supplies a credential. Wiring the address up anyway would build a cluster that
looks healthy and whose every worker fails to connect, with a failure that reads
as a network problem. The stacks refuse the mode instead, so you find out in a
five-minute plan rather than after an apply. Lifting this needs a change in the
application.

**`self_hosted` puts two databases on your managed instance.** They are
Temporal's own — `temporal` and `temporal_visibility` — with schemas Temporal
creates and migrates. This matters more than their size suggests: Temporal's
database grows **faster than the application's own** (5.76 MB per 1 000 runs,
measured in [sizing.md](../size-and-cost/sizing.md)). A backup that dumps only `tamtree` is not
backing up your run history. See [backup-restore.md](../keep-it-running/backup-restore.md).

One more thing that cannot be undone: `temporal_num_history_shards` is fixed at
creation. Changing it on a live cluster corrupts task routing, and the only
migration is a new cluster and a replay. The default of 512 is right for
anything these stacks size.

## State backends

The stacks ship **no backend block**, so state is local by default. That is
deliberate — a first apply should not require you to have provisioned a bucket
first — and it is not where to leave it for anything you care about.

An S3-compatible backend, which works against AWS S3, Cloudflare R2, MinIO,
Hetzner Object Storage and the rest:

```hcl
terraform {
  backend "s3" {
    bucket = "my-tamtree-state"
    key    = "aws-eks/terraform.tfstate"
    region = "eu-central-1"

    # Non-AWS S3-compatible endpoints need these; drop them on real AWS.
    # endpoints                   = { s3 = "https://<accountid>.r2.cloudflarestorage.com" }
    # skip_credentials_validation = true
    # skip_region_validation      = true
    # use_path_style              = true
  }
}
```

Or GCS:

```hcl
terraform {
  backend "gcs" {
    bucket = "my-tamtree-state"
    prefix = "gcp-gke"
  }
}
```

Enable **versioning** on the bucket. State corruption is recoverable if you kept
the previous version and unrecoverable if you did not. Enable **encryption**,
and restrict read access — see the secrets section above for why that is a
security boundary rather than housekeeping.

Use a distinct `key`/`prefix` per stack. Two stacks sharing one state file will
each plan to destroy the other's resources.

## Lockfiles

`.terraform.lock.hcl` is committed per stack. It pins provider versions *and
their checksums*, so `init` on another machine resolves to the same providers
rather than to whatever is current. Regenerate deliberately:

```sh
tofu init -upgrade                              # your platform only
tofu providers lock -platform=darwin_arm64 \
                    -platform=linux_amd64 \
                    -platform=linux_arm64       # every platform your team uses
```

The multi-platform form matters on mixed teams: a lockfile generated on one
architecture makes `init` fail on another, and it reads as a broken lockfile
rather than an incomplete one.

## Upgrading

An upgrade is a version variable and a plan. Nothing here needs a special
procedure — which is the point of pinning everything in the first place.

```sh
# Application: chart and image move together on a release.
tofu plan -var chart_version=0.2.0 -var image_tag=v0.2.0
tofu apply -var chart_version=0.2.0 -var image_tag=v0.2.0
```

**Read the plan.** Some changes replace rather than update, and on the data
resources that matters:

| Change | What it does |
|---|---|
| `chart_version`, `image_tag` | Rolling update. Migrations and `provision-roles` run as chart hooks. |
| `kubernetes_version` | Control plane, then nodes. Do it one minor at a time. |
| `postgres_version` major | **In-place major upgrade or replacement** — take a snapshot first. |
| `node_machine_type` / `node_instance_types` | Replaces the node pool. Pods reschedule; PodDisruptionBudgets keep it orderly. |
| `temporal_num_history_shards` | **Do not.** See above. |
| `vpc_cidr`, subnet ranges | Replaces the network, and everything in it. |

The application's own upgrade ordering — migrations before `provision-roles`
before serving traffic — is the chart's job and happens inside the release.
[kubernetes.md](kubernetes.md) covers it.

## Teardown

Neither Kubernetes stack destroys on the first attempt, deliberately. The two
guards exist because the alternative is a stack where a mistyped workspace name
deletes a production database.

```sh
# aws-eks
tofu apply -var db_deletion_protection=false
tofu apply -var bucket_force_destroy=true
tofu destroy

# gcp-gke
tofu apply -var db_deletion_protection=false
tofu apply -var bucket_force_destroy=true
tofu destroy
```

Two things commonly outlive a destroy:

- **A load balancer**, if the Service that created it was removed after the
  network it depended on. Delete the `ingress-nginx` release first.
- **On GCP, the private-services peering**, which cannot release its reserved
  range until the Cloud SQL instance is actually gone.

On the single-VM stacks, the Hetzner volume's `prevent_destroy` will stop a
destroy until you remove it — which is the guard working, not a problem.

## What CI checks, and what it cannot

CI runs `tofu fmt -check`, `init -backend=false`, `validate` and `tflint` across
every module and stack, and renders the chart values each Kubernetes stack
generates against the real chart. It holds **no cloud credentials, ever** —
`plan` and `apply` are yours, against your own account.

That is a real limit, and it is worth stating rather than implying. Validation
proves the configuration is internally consistent and that every argument and
module input exists. It cannot prove that an instance class is offered in your
region, that an API is enabled, that a quota allows the node pool, or that a
provider's behaviour matches its schema. **Those surface at `plan`** — so run one
and read it before you apply.

No stack in this repository has been applied against a live cloud API.
