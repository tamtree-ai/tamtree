# Module: `cloud-init-compose`

Renders the cloud-config that turns a bare Ubuntu server into the production Compose shape from
[docs/self-hosting/choose-a-setup/one-server.md](../../../../docs/self-hosting/choose-a-setup/one-server.md): Docker, a non-root operator,
file-backed secrets, the prod overlay behind Caddy, ufw, and the backup sidecar.

**It touches no cloud API.** The module has one output that matters — a string — so the same code
drives Hetzner, DigitalOcean, or a VM you built by hand:

```sh
tofu output -raw cloud_init > user-data.yaml   # then paste it into any provider's user-data field
```

```hcl
module "boot" {
  source = "../../modules/cloud-init-compose"

  domain              = "tamtree.example.com"
  acme_email          = "ops@example.com"
  tamtree_ref         = "v0.1.0"
  ssh_authorized_keys = [file("~/.ssh/id_ed25519.pub")]

  enable_backup     = true
  restic_repository = "s3:s3.eu-central-1.amazonaws.com/my-backups/tamtree"
  restic_env = {
    AWS_ACCESS_KEY_ID     = var.backup_access_key
    AWS_SECRET_ACCESS_KEY = var.backup_secret_key
  }
}
```

## Inputs

| Name | Type | Default | Description |
|---|---|---|---|
| `domain` | string | — | Public hostname. **Must resolve to the server before first boot** or ACME fails and Caddy retries with backoff. |
| `acme_email` | string | — | Let's Encrypt contact. Applied by patching the Caddyfile (see below). |
| `tamtree_ref` | string | — | Git tag or SHA to deploy. `main` is rejected. |
| `tamtree_repo_url` | string | the public repo | Where to clone the deployment files from. |
| `tamtree_image` | string | `""` | Published image to run. Empty builds on the box — slow, and needs RAM a small VM may not have. |
| `operator_user` | string | `tamtree` | Non-root user, added to `docker`. |
| `ssh_authorized_keys` | list(string) | `[]` | Keys for that user. Empty means no SSH except the provider's root injection. |
| `ssh_allowed_cidr` | string | `0.0.0.0/0` | Source range ufw accepts SSH from. |
| `timezone` | string | `UTC` | Affects log timestamps and the backup schedule. |
| `enable_minio` | bool | `false` | Bundled MinIO as the object store. Off uses `file://`, correct for one VM. |
| `enable_backup` | bool | `true` | Backup sidecar. Silently inert without `restic_repository`. |
| `restic_repository` | string | `""` | restic target. **Local paths are rejected** — see below. |
| `restic_env` | map(string) | `{}` | Extra restic environment (S3 credentials). Sensitive; written 0600. |
| `backup_schedule` | string | `0 3 * * *` | supercronic schedule. |
| `memory_limit` | string | `2560m` | App container `mem_limit`. Lower it with postgres on a 4 GB box. |
| `root_key` | string | generated | `TAMTREE_ROOT_KEY`. Rotating it strands stored credentials. |
| `jwt_secret` | string | generated | `TAMTREE_JWT_SECRET`. Rotating it logs everyone out. |
| `postgres_password` | string | generated | Owner role password for the bundled Postgres. |

## Outputs

| Name | Sensitive | Description |
|---|---|---|
| `cloud_init` | ✅ | The rendered cloud-config. Feed it to your provider's user-data. |
| `url` | | `https://<domain>`. |
| `restic_password` | ✅ | **Store this outside state.** Without it the backups cannot be read. |
| `grafana_password` | ✅ | For the monitoring profile, if you enable it later. |
| `compose_profiles` | | Which profiles first boot brings up. |

## Things worth knowing before you use it

**Secrets are generated, not required.** Leave `root_key`, `jwt_secret` and `postgres_password`
empty and the module mints them. They are held in `random_password` resources, so a re-apply does
**not** rotate a live installation's secrets out from under it. The three runtime role passwords are
never operator-supplied at all: they exist only inside the runtime URLs, because `provision-roles`
mints each login from its URL file and one source of truth per role is the point (SEC-C1).

Everything generated lands in **state** and in **cloud-init user-data**. Read
[the state warning](../../README.md) before your first apply — it is the most important thing in
this directory.

**The ACME email is applied by patching the Caddyfile, not by templating.** The Caddyfile has no
conditionals, so an unset variable would expand to a bare `email` token and crash-loop the proxy;
the shipped file therefore documents it as a hand edit. First boot performs that edit with `sed`,
idempotently, and then greps to confirm it took rather than assuming. Automating a documented manual
step is what this module is for.

**`restic_repository` rejects local paths.** A backup on the disk you are backing up survives
exactly the failures that do not matter. The validation is a `startswith("/")` check, so it catches
the common mistake and not a determined one.

**`docker` group membership is root-equivalent.** The operator user can mount the host filesystem
into a container. That is the standard trade for a non-root user who can run `compose`, and on a
single-VM install it is usually the right one — but it means "non-root operator" is a convenience
here, not a security boundary.

**First boot is re-runnable.** Every step is idempotent and the whole thing lives in
`/opt/tamtree/first-boot.sh`. If boot fails — DNS not propagated, a bad ref, a full disk — fix the
cause and re-run it over SSH rather than rebuilding the server:

```sh
sudo bash /opt/tamtree/first-boot.sh
```

**Expect several minutes.** Package installation, a Docker pull and the migrate/provision-roles jobs
all happen before the studio answers. `cloud-init status --wait` blocks until it is done, and
`/var/log/cloud-init-output.log` is where to look when it is not.
