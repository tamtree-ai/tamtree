# Infrastructure as code (OpenTofu)

`deploy/tofu/` takes a fresh cloud account to a running, TLS-terminated, backed-up Tamtree with
one `tofu apply`. It provisions the **single-VM tier** described in
[docs/self-hosting/choose-a-setup/one-server.md](../../docs/self-hosting/choose-a-setup/one-server.md) — the same Compose shape, placed on a
server for you instead of by you.

```sh
cd deploy/tofu/stacks/hetzner-single-vm
cp terraform.tfvars.example terraform.tfvars   # fill in domain, email, token
tofu init
tofu plan
tofu apply
```

## The tool: OpenTofu, and why not Terraform

**OpenTofu ([opentofu.org](https://opentofu.org)) — MPL-2.0, Linux Foundation.** Install it with
`brew install opentofu`, your distro's package, or the project's installer.

The choice is forced, not aesthetic:

| Tool | Licence | Verdict |
|---|---|---|
| Terraform ≥ 1.6 | **BUSL-1.1** | §18.3 names BUSL as forbidden, and the licence audit fails on it by marker. Not available to this project. |
| Terraform ≤ 1.5.7 | MPL-2.0 | End of life. No security patches. |
| **OpenTofu** | **MPL-2.0** | Maintained, permissive enough, and a drop-in for the HCL here. |

Everything under `deploy/tofu/` declares `required_version >= 1.5`, so **Terraform 1.5.x also runs
these stacks** if that is what you already have. We test with OpenTofu.

> **Licence note, stated plainly because you may have a policy about it.** OpenTofu is **MPL-2.0**,
> which is a weak copyleft and is *not* on the §18.3 dependency allowlist. §18.3 was clarified
> (2026-07-28) to govern **linked dependencies** — things that ship inside Tamtree — rather than
> standalone tools an operator installs and runs. OpenTofu links to nothing here: it reads HCL and
> calls cloud APIs. If your organisation's policy covers operator tooling too, nothing in this
> directory is required — the stacks provision the same Compose shape you can stand up by hand from
> `docs/self-hosting/choose-a-setup/one-server.md`.

## ⚠️ State contains every secret

This is the thing to understand before your first `apply`.

The stacks **generate** the root key, the JWT secret, the database role passwords, the MinIO
credentials and the restic password, so that a working install needs no secret material in your
`.tfvars`. Generated or supplied, all of it lands in **state**, in cleartext. So does the rendered
cloud-init.

Consequences:

- **Never commit `terraform.tfstate`.** The repo's `.gitignore` covers it; do not work around that.
- **Encrypt state at rest.** OpenTofu has built-in state encryption
  (`terraform { encryption { … } }`) — use it, or use a backend that encrypts.
- **Treat the state file like a password vault**, because that is what it is.
- `tofu output` marks these sensitive, so they will not print by accident. Read one deliberately
  with `tofu output -raw restic_password`.

**Store the restic password somewhere other than state.** Without it the backups cannot be read,
and a disaster that destroys your state file destroys the ability to restore from the backups it
created — which is the one failure a backup system must not have.

### A second exposure: cloud-init user-data

The secrets reach the server as **cloud-init user-data**, which most providers keep retrievable —
from the instance metadata service (so any process on the box, and any SSRF in a workload, can read
it) and often from the provider API for the life of the server. This is normal for the pattern and
it is still worth knowing:

- Anything that can reach `169.254.169.254` from that server can read your root key.
- Rotating a secret means re-rendering user-data, which most providers only apply on rebuild.

If that is not acceptable for your environment, the single-VM tier is the wrong shape: use the
Kubernetes path with a real secret manager
([docs/self-hosting/choose-a-setup/kubernetes.md](../../docs/self-hosting/choose-a-setup/kubernetes.md)) and `secrets.existingSecret`.

## Backends

The stacks ship **no backend block**, so state is local by default. That is deliberate — a first
`apply` should not require you to have provisioned a bucket first — and it is not where you should
leave it for anything you care about.

An S3-compatible backend, which works against AWS S3, Cloudflare R2, MinIO, Hetzner Object Storage
and the rest:

```hcl
terraform {
  backend "s3" {
    bucket = "my-tamtree-state"
    key    = "hetzner-single-vm/terraform.tfstate"
    region = "auto"

    # Non-AWS S3-compatible endpoints need these; drop them on real AWS.
    endpoints                   = { s3 = "https://<accountid>.r2.cloudflarestorage.com" }
    skip_credentials_validation = true
    skip_region_validation      = true
    skip_requesting_account_id  = true
    use_path_style              = true
  }
}
```

Credentials come from the environment (`AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`), never from
the file. Add encryption on the bucket, and versioning — state corruption is recoverable if you
kept the previous version and unrecoverable if you did not.

## Lockfiles

**`.terraform.lock.hcl` is committed per stack.** It pins provider versions *and their checksums*,
so `tofu init` on another machine resolves to the same providers rather than to whatever is current.
Regenerate deliberately:

```sh
tofu init -upgrade                              # your platform only
tofu providers lock -platform=darwin_arm64 \
                    -platform=linux_amd64 \
                    -platform=linux_arm64       # all the platforms your team uses
```

The multi-platform form matters on mixed teams: a lockfile generated on one architecture makes
`init` fail on another, which reads as a broken lockfile rather than an incomplete one.

## Layout

```
deploy/tofu/
  modules/
    cloud-init-compose/     provider-agnostic first boot (the single-VM tier)
    temporal-selfhosted/    the official Temporal chart against any Postgres
    tamtree-chart-values/   the values contract between stack and chart
  stacks/
    hetzner-single-vm/      one Hetzner server, firewall, volume, DNS
    do-single-vm/           DigitalOcean, optional managed Postgres
    aws-eks/                EKS, RDS, ElastiCache, S3 via IRSA
    gcp-gke/                GKE, Cloud SQL, Memorystore, GCS
```

Modules are provider-agnostic wherever they can be, and all three genuinely are:
`cloud-init-compose` renders a cloud-config and touches no cloud API, so the same module drives
every single-VM stack — and a VM you made by hand, if you want the first-boot script without the
provisioning. `temporal-selfhosted` touches only Kubernetes and Helm, so it takes an RDS endpoint
or a Cloud SQL one without knowing the difference. `tamtree-chart-values` creates nothing at all,
which is what lets CI render it with dummy inputs and check it against the real chart with no cloud
account (`scripts/check_tofu_chart_values.py`).

The single-VM stacks stay hand-rolled; the EKS stack uses the community VPC and EKS modules. That
asymmetry is deliberate — a private-subnet EKS VPC is route tables, NAT gateways, and the two
`kubernetes.io/role` subnet tags without which a LoadBalancer Service silently never provisions,
and hand-rolling that from a repository with no AWS account to test against is how you ship
something that has never worked. GKE needs less of it, so it is hand-rolled too.

Per-provider `dns` and `firewall` wrappers are written **when a stack consumes them**, not before.
An unused provider wrapper is a maintenance cost with no reader.

## CI

CI runs `tofu fmt -check`, `tofu init -backend=false`, `tofu validate` and `tflint` across every
module and stack. It never runs `plan` or `apply` and holds **no cloud credentials** — plan and
apply are yours to run, against your own account.

That is a real limit on what CI can tell you: a stack that validates can still fail at `plan`
against a live API (a wrong resource argument, a provider-version behaviour change). Run `tofu plan`
yourself before trusting a stack.
