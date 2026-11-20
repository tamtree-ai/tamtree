# Infrastructure as code

Build a running Tamtree in a fresh cloud account with one of two OpenTofu stacks, then keep its state safe and tear it down. Both build a single server running Docker Compose.

!!! info "Before you start"
    For operators who manage infrastructure with OpenTofu or Terraform. You need a cloud account with an API token or a signed-in command-line tool, a domain, and [OpenTofu](https://opentofu.org) installed. A stack takes about 30 minutes.

## Pick a stack

| Stack | Runs on | Databases and storage |
|---|---|---|
| [`hetzner-single-vm`](#hetzner-single-vm) | One server, Docker Compose | All bundled on the server |
| [`do-single-vm`](#do-single-vm) | One server, Docker Compose | Managed Postgres and Spaces, both optional |

Choose by size, using the bands in [Sizing](../size-and-cost/sizing.md). One server carries a team. When you need more workers than one machine holds, or one machine being a single point of failure is unacceptable, run the [Helm chart](kubernetes.md) on a Kubernetes cluster instead.

!!! note "Not yet applied against a real cloud"
    CI checks every stack for consistency (see [What CI checks](#what-ci-checks-and-what-it-cannot)), but no stack in this repository has been applied against a live cloud API yet. Read your first `plan` before you apply it.

??? note "Why OpenTofu and not Terraform"
    Terraform 1.6 and later is licensed BUSL-1.1, which Tamtree's licence policy forbids, and the licence audit fails on it. Terraform 1.5.7 and earlier is MPL-2.0 but no longer gets security patches. OpenTofu is MPL-2.0, maintained, and runs this HCL unchanged.

    Every module declares `required_version >= 1.5`, so Terraform 1.5.x also runs these stacks if you already have it. The project tests with OpenTofu. [`deploy/tofu/README.md`](https://github.com/tamtree-ai/tamtree/blob/main/deploy/tofu/README.md) gives the full reasoning, including why OpenTofu's own MPL-2.0 licence is acceptable: the policy covers libraries Tamtree links against, and OpenTofu is a separate tool an operator installs.

## Keep the state file secret

The stacks generate the root key, the JWT secret, the database role passwords, the object storage credentials and the restic password, so a working install needs no secrets in your `.tfvars` file. Generated or supplied, every one of them is written to the OpenTofu state, in plain text.

!!! warning "Anyone who can read the state can read every credential"
    - **Never commit `terraform.tfstate`.** `.gitignore` already excludes it; do not work around that.
    - **Encrypt the state.** OpenTofu has built-in state encryption (`terraform { encryption { … } }`), or use a backend that encrypts.
    - **Treat the state like a password vault,** and decide on purpose who can read the backend.
    - **Save the root key somewhere else too:** `tofu output -raw root_key`. Without it, the credentials stored in a restored backup cannot be read. The same goes for the restic password on the single-server stacks.

These stacks have one more exposure. Secrets reach the server as cloud-init user data, which most providers keep readable from the instance metadata service for the life of the server. Anything on that server that can reach `169.254.169.254` can read your root key. If that is not acceptable, run the Helm chart on Kubernetes and keep the secrets in a secret manager, passed to the chart with `secrets.existingSecret` (see [Running on Kubernetes](kubernetes.md)).

## Sign in to your provider

No stack asks you to put a credential in a variable. Each uses whatever your command-line tool is already signed in with:

```sh
# Hetzner
export HCLOUD_TOKEN=...

# DigitalOcean
export DIGITALOCEAN_TOKEN=...
```

A token saved in a file tends to end up in a backup or a repository. That is why `.gitignore` excludes `*.tfvars`, keeping only `*.tfvars.example` in Git.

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
- a 40 GB volume mounted at `/var/lib/docker`, so images, Docker volumes and the database do not share the root disk, protected with `prevent_destroy` so rebuilding the server never deletes the database;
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

- **`use_managed_pg`** replaces the Postgres container with a managed cluster. Temporal's two databases move to the same cluster, because a second cluster would double the bill, and the bundled Postgres is removed from the server.
- **`use_spaces_backup`** creates a private Spaces bucket with versioning turned on and sends restic backups to it. Spaces keys are separate from the API token; create them under **API → Spaces Keys**.

## Store the state remotely

The stacks ship with no backend block, so state stays on your machine by default. That keeps the first apply simple, since you do not need a bucket before you start, but move it before you rely on the deployment. After adding a backend block, run `tofu init -migrate-state` to copy the local state into it.

An S3-compatible backend works with AWS S3, Cloudflare R2, MinIO, Hetzner Object Storage and others:

```hcl
terraform {
  backend "s3" {
    bucket = "my-tamtree-state"
    key    = "hetzner-single-vm/terraform.tfstate"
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
    prefix = "do-single-vm"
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

Use the second form on a team with mixed machines. A lockfile made on one architecture makes `init` fail on another, because it lacks the checksums for the other platforms.

## Tear down

On Hetzner, the volume's `prevent_destroy` stops a destroy. To delete the volume on purpose, remove the `prevent_destroy = true` line from the volume's `lifecycle` block in `deploy/tofu/stacks/hetzner-single-vm/main.tf` first.

## What CI checks, and what it cannot

CI runs `tofu fmt -check`, `init -backend=false`, `validate` and `tflint` on every module and stack. CI never holds cloud credentials, so `plan` and `apply` are yours to run, in your own account.

Validation proves the configuration is consistent and that every argument and module input exists. It cannot prove that a machine type is offered in your region, that an API is turned on, that your quota allows the node pool, or that a provider behaves the way its schema says. Those problems appear at `plan`, so run one and read it before you apply. No stack has yet been applied against a live cloud API.

## Next

- [Running on Kubernetes](kubernetes.md), for the Helm chart on a cluster you run
- [What it costs](../size-and-cost/costs.md), for the monthly price of each stack
- [Backup and restore](../keep-it-running/backup-restore.md)
