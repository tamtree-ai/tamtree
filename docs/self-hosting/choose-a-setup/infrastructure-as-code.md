# Infrastructure as code

Build a running Tamtree in a fresh cloud account with one of four OpenTofu stacks, then keep it upgraded and tear it down safely. Two stacks build a single server; two build a managed Kubernetes cluster with managed databases and storage.

!!! info "Before you start"
    For operators who manage infrastructure with OpenTofu or Terraform. You need a cloud account, its command-line tool signed in, a domain, and [OpenTofu](https://opentofu.org) installed. A single-server stack takes about 30 minutes; a Kubernetes stack about an hour, most of it waiting for the cloud.

## Pick a stack

| Stack | Runs on | Databases and storage |
|---|---|---|
| [`hetzner-single-vm`](#hetzner-single-vm) | One server, Docker Compose | All bundled on the server |
| [`do-single-vm`](#do-single-vm) | One server, Docker Compose | Managed Postgres and Spaces, both optional |
| [`aws-eks`](#aws-eks) | Kubernetes | RDS, ElastiCache, S3 |
| [`gcp-gke`](#gcp-gke) | Kubernetes | Cloud SQL, Memorystore, GCS |

Choose by size, using the bands in [Sizing](../size-and-cost/sizing.md). One server carries a team comfortably. Kubernetes starts to pay for itself when you need more workers than one machine holds, or when one machine being a single point of failure is unacceptable.

??? note "Why OpenTofu and not Terraform"
    Terraform 1.6 and later is licensed BUSL-1.1, which Tamtree's licence policy forbids, and the licence audit fails on it. Terraform 1.5.7 and earlier is MPL-2.0 but no longer gets security patches. OpenTofu is MPL-2.0, maintained, and runs this HCL unchanged.

    Every module declares `required_version >= 1.5`, so Terraform 1.5.x also runs these stacks if you already have it. The project tests with OpenTofu. [`deploy/tofu/README.md`](https://github.com/checkolo/tamtree/blob/main/deploy/tofu/README.md) gives the full reasoning, including why OpenTofu's own MPL-2.0 licence is acceptable: the policy covers libraries Tamtree links against, and OpenTofu is a separate tool an operator installs.

## Keep the state file secret

The stacks generate the root key, the JWT secret, the database role passwords, the object storage credentials and the restic password, so a working install needs no secrets in your `.tfvars` file. Generated or supplied, every one of them is written to the OpenTofu state, in plain text.

!!! warning "Anyone who can read the state can read every credential"
    - **Never commit `terraform.tfstate`.** `.gitignore` already excludes it; do not work around that.
    - **Encrypt the state.** OpenTofu has built-in state encryption (`terraform { encryption { … } }`), or use a backend that encrypts.
    - **Treat the state like a password vault,** and decide on purpose who can read the backend.
    - **Save the root key somewhere else too:** `tofu output -raw root_key`. Without it, the credentials stored in a restored backup cannot be read. The same goes for the restic password on the single-server stacks.

The single-server stacks have one more exposure. Secrets reach the server as cloud-init user data, which most providers keep readable from the instance metadata service for the life of the server. Anything on that server that can reach `169.254.169.254` can read your root key. If that is not acceptable, use a Kubernetes stack with a real secret manager and `secrets.existingSecret`.

## Sign in to your provider

No stack asks you to put a credential in a variable. Each uses whatever your command-line tool is already signed in with:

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

A token saved in a file ends up in backups, in screen shares and, sooner or later, in a repository. That is why `.gitignore` excludes `*.tfvars`, keeping only `*.tfvars.example` in Git.

## The single-server stacks

[Provisioning on a cloud provider](cloud-providers.md) walks through both of these, including DNS, backups and the DigitalOcean options. This section lists what each one builds.

### `hetzner-single-vm`

```sh
cd deploy/tofu/stacks/hetzner-single-vm
cp terraform.tfvars.example terraform.tfvars   # domain, email, ref, SSH key
export HCLOUD_TOKEN=...
tofu init && tofu plan && tofu apply
```

It creates:

- a `cpx31` server, with 4 vCPU and 8 GB (the team size);
- a 40 GB volume mounted at `/var/lib/docker`, so images and the database do not share the root disk, protected with `prevent_destroy` so rebuilding the server never deletes the database;
- a cloud firewall;
- a first boot that clones the repository, generates every secret, and starts the production Compose setup behind Caddy.

The stack does not manage DNS. It prints the records to create. Point DNS at the server as soon as you have its IP address: Caddy asks for a certificate when it starts, and retries, waiting longer each time, until the name resolves.

### `do-single-vm`

```sh
cd deploy/tofu/stacks/do-single-vm
cp terraform.tfvars.example terraform.tfvars
export DIGITALOCEAN_TOKEN=...
tofu init && tofu plan && tofu apply
```

It builds the same kind of server, with two extra settings:

- **`use_managed_pg`** replaces the Postgres container with a managed cluster. Temporal's two databases move with it, because on this tier they cannot sit on a separate instance, and the bundled Postgres is removed from the server.
- **`use_spaces_backup`** creates a private Spaces bucket with versioning turned on and sends restic backups to it. Spaces keys are separate from the API token; create them under **API → Spaces Keys**.

It uses a reserved IP address, which you can create and point DNS at before the server exists. On Hetzner the address exists only after `apply`.

## The Kubernetes stacks

Each Kubernetes stack builds the cluster and its managed services, then installs the [Helm chart](kubernetes.md) into it, already connected.

```mermaid
flowchart LR
    T["tofu apply"] --> N["Network"]
    N --> C["Kubernetes cluster"]
    N --> M[("Managed Postgres,<br/>Redis, object storage")]
    C --> H["Helm chart<br/>(skip with deploy_app = false)"]
    M -. "addresses and credentials" .-> H
```

### `aws-eks`

```sh
cd deploy/tofu/stacks/aws-eks
cp terraform.tfvars.example terraform.tfvars   # domain at minimum
export AWS_PROFILE=my-profile
tofu init && tofu plan && tofu apply
```

It creates:

- a VPC across two availability zones, with one NAT gateway and an S3 gateway endpoint;
- an EKS cluster with one managed node group on Graviton (arm64) machines;
- RDS PostgreSQL 16, ElastiCache Redis and a private S3 bucket;
- ingress-nginx behind a Network Load Balancer, KEDA, and the Tamtree chart from GHCR.

cert-manager and external-dns are off by default; turn them on with `install_cert_manager` and `install_external_dns`.

The object storage needs no stored credential. The app takes on an IAM role through the cluster's OIDC provider (IRSA), and that role is bound to exactly one Kubernetes service account. There is no access key to leak or rotate.

### `gcp-gke`

```sh
gcloud services enable container.googleapis.com sqladmin.googleapis.com \
  redis.googleapis.com servicenetworking.googleapis.com \
  iam.googleapis.com storage.googleapis.com

cd deploy/tofu/stacks/gcp-gke
cp terraform.tfvars.example terraform.tfvars   # project_id and domain
gcloud auth application-default login
tofu init && tofu plan && tofu apply
```

It creates:

- a VPC with secondary ranges for pods and services, and Cloud NAT;
- a GKE cluster in one zone by default, with private nodes and Workload Identity;
- Cloud SQL PostgreSQL 16 on a private IP, Memorystore Redis and a GCS bucket;
- ingress-nginx, KEDA, and the Tamtree chart.

**One zone by default, to save money.** GKE charges a flat $0.10 an hour per cluster whatever its layout. Its free tier, $74.40 a month in credits per billing account, covers zonal and Autopilot clusters only. A regional cluster (`regional = true`) therefore pays the full fee of about $73 a month that a first zonal cluster does not, and also multiplies `node_count` by the number of zones in the region. [What it costs](../size-and-cost/costs.md) prices both.

**The object storage here uses a key.** Tamtree talks to object storage over the S3 protocol, with `boto3` as its only client. GCS is reached through its S3-compatible XML API, which accepts HMAC keys, and Workload Identity issues OAuth tokens that `boto3` cannot send. The stack creates one HMAC key limited to a single bucket and says so in its outputs. Workload Identity is still turned on and bound, because other services you add later will want it, and turning it on afterwards means recreating the node pools. Finding 31 in [Deployment review](../../contributing/ship-it/deployment-review.md) has the details.

### The first apply may take two steps

OpenTofu sets up the Kubernetes and Helm providers from the cluster's own outputs, and on a first apply those outputs do not exist yet. If OpenTofu stops with an error about an unknown provider configuration, build the cluster first, then everything else:

```sh
tofu apply -target=module.eks                    # aws-eks
tofu apply -target=google_container_cluster.this # gcp-gke
tofu apply
```

This is a known limit of building a cluster and installing into it in one stack. It is also why `deploy_app` exists: set it to `false` to build only the infrastructure, which is what you want when Argo CD or Flux manages your workloads.

### Choose how Temporal runs

Both Kubernetes stacks take a `temporal_mode`:

| Mode | What runs | Use it for |
|---|---|---|
| `self_hosted` (default) | The official Temporal chart, keeping its data on the stack's managed Postgres | Any real use |
| `bundled` | The Tamtree chart's single-container Temporal | An afternoon's evaluation |
| `cloud` | Refused when you run `plan` | Nothing yet |

`cloud` is refused because Temporal Cloud requires mTLS or an API key on every connection, and Tamtree's Temporal client supports neither: it connects with an address, a namespace and a data converter, and no setting passes a credential. A cluster built that way would look healthy while every worker failed to connect, and the failure would look like a network problem. Refusing at `plan` time tells you in five minutes. Supporting Temporal Cloud needs a change in Tamtree itself.

`self_hosted` puts two more databases on your managed Postgres, `temporal` and `temporal_visibility`. Temporal creates and migrates their schemas. They grow faster than Tamtree's own database (5.76 MB per 1,000 runs, measured in [Sizing](../size-and-cost/sizing.md)), so a backup that dumps only `tamtree` does not include your run history. See [Backup and restore](../keep-it-running/backup-restore.md).

!!! warning "Choose the shard count once"
    `temporal_num_history_shards` is fixed when the cluster is created. Changing it on a live cluster breaks task routing, and the only way out is a new cluster and a replay. The default, 512, suits every size these stacks build.

## Store the state remotely

The stacks ship with no backend block, so state stays on your machine by default. That keeps the first apply simple, since you do not need a bucket before you start, but move it before you rely on the deployment.

An S3-compatible backend works with AWS S3, Cloudflare R2, MinIO, Hetzner Object Storage and others:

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

On the state bucket:

- **Turn on versioning.** A corrupted state can be recovered if you kept the previous version, and cannot if you did not.
- **Turn on encryption and limit who can read it.** As [Keep the state file secret](#keep-the-state-file-secret) explains, reading the state means reading every credential.
- **Give each stack its own `key` or `prefix`.** Two stacks sharing one state file will each plan to destroy the other's resources.

## Lockfiles

Each stack commits its `.terraform.lock.hcl`. It pins provider versions and their checksums, so `init` on another machine gets exactly the same providers. Update it on purpose:

```sh
tofu init -upgrade                              # your platform only
tofu providers lock -platform=darwin_arm64 \
                    -platform=linux_amd64 \
                    -platform=linux_arm64       # every platform your team uses
```

Use the second form on a team with mixed machines. A lockfile made on one architecture makes `init` fail on another, and the error looks like a broken lockfile when it is only an incomplete one.

## Upgrade

An upgrade is a change to a version variable, then a plan and an apply. Because everything is pinned, there is no special procedure.

```sh
# Application: chart and image move together on a release.
tofu plan -var chart_version=0.2.0 -var image_tag=v0.2.0
tofu apply -var chart_version=0.2.0 -var image_tag=v0.2.0
```

Read the plan before you apply. Some changes replace a resource instead of updating it, and for the databases that matters:

| Change | What happens |
|---|---|
| `chart_version`, `image_tag` | A rolling update. Migrations and `provision-roles` run as chart hooks. |
| `kubernetes_version` | The control plane, then the nodes. Move one minor version at a time. |
| `postgres_version`, major | An in-place major upgrade or a replacement. **Take a snapshot first.** |
| `node_machine_type` / `node_instance_types` | Replaces the node pool. Pods move to the new nodes; PodDisruptionBudgets keep it orderly. |
| `temporal_num_history_shards` | **Do not change it.** See [Choose how Temporal runs](#choose-how-temporal-runs). |
| `vpc_cidr`, subnet ranges | Replaces the network and everything in it. |

The chart handles Tamtree's own order inside the release: migrations, then `provision-roles`, then serving traffic. [Running on Kubernetes](kubernetes.md) covers it.

## Tear down

Neither Kubernetes stack can be destroyed in one step. Two guards stop it, so that a mistyped workspace name cannot delete a production database:

- `db_deletion_protection` (on by default) refuses to delete the database;
- `bucket_force_destroy` (off by default) stops OpenTofu from emptying the object storage bucket, so destroying a bucket with files in it fails.

Turn both off, then destroy:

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

Two things often survive a destroy:

- **A load balancer,** if the Service that created it was removed after the network it depended on. Delete the `ingress-nginx` release first.
- **On GCP, the private services peering,** which cannot release its reserved range until the Cloud SQL instance is fully gone.

On Hetzner, the volume's `prevent_destroy` stops a destroy until you remove it from the configuration. That is the guard doing its job.

## What CI checks, and what it cannot

CI runs `tofu fmt -check`, `init -backend=false`, `validate` and `tflint` on every module and stack, and renders the chart values each Kubernetes stack produces against the real chart. CI never holds cloud credentials, so `plan` and `apply` are yours to run, in your own account.

Validation proves the configuration is consistent and that every argument and module input exists. It cannot prove that a machine type is offered in your region, that an API is turned on, that your quota allows the node pool, or that a provider behaves the way its schema says. Those problems appear at `plan`, so run one and read it before you apply.

!!! warning "Not yet applied against a real cloud"
    No stack in this repository has been applied against a live cloud API. Read your first `plan` with that in mind.

## Next

- [Running on Kubernetes](kubernetes.md), for the chart these stacks install
- [What it costs](../size-and-cost/costs.md), for the monthly price of each stack
- [Backup and restore](../keep-it-running/backup-restore.md)
