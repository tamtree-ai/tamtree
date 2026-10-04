# `temporal-selfhosted`

A Temporal cluster from the [official chart](https://go.temporal.io/helm-charts),
storing its state in a Postgres instance you already have.

Cloud-agnostic by construction: it uses only the Kubernetes and Helm providers.
The EKS stack hands it an RDS endpoint, the GKE stack hands it a Cloud SQL one,
and the module cannot tell the difference.

```hcl
module "temporal" {
  source = "../../modules/temporal-selfhosted"

  db_host     = aws_db_instance.this.address
  db_user     = aws_db_instance.this.username
  db_password = random_password.db_owner.result
}

# What the app connects to:
#   module.temporal.frontend_address
```

## What it creates

| | |
|---|---|
| Namespace | `temporal` (toggle off if something else owns it) |
| Secret | `<release>-db`, holding the Postgres password |
| Helm release | frontend, history, matching, internal worker, Web UI |
| Databases | `temporal` and `temporal_visibility`, **on your instance** |

## Things worth knowing before you use it

**Temporal's databases are not your database.** It creates and owns two of its
own on the instance you point it at. They matter more than their size suggests:
P1 measured Temporal's database growing at 5.76 MB per 1 000 runs — *larger than
the application's own growth*. Any backup story that dumps only the `tamtree`
database is not backing up your run history. See `docs/self-hosting/keep-it-running/backup-restore.md`.

**`num_history_shards` cannot be changed.** Not by upgrade, not by editing
config. Changing it on a live cluster corrupts task routing; the only migration
is a new cluster and a replay. 512 (the default) is right for anything these
stacks size.

**The password never enters the Helm values.** It goes into a Kubernetes Secret,
and the chart's Helm-specific `existingSecret`/`secretKey` keys wire it in as an
environment variable — the rendered server config holds
`{{ env "TEMPORAL_DEFAULT_STORE_PASSWORD" }}`, not the password. Verified by
rendering.

**Schema Jobs do not run as Helm hooks.** The chart's own guidance is to turn
hooks off under Terraform, and this module follows it (`use_helm_hooks`). The
consequence is visible and worth expecting: the server pods can start before the
schema exists, crash, and restart a few times until the Job finishes. That
settles on its own. A release reporting success while the schema silently never
ran would not.

**The Web UI has no authentication.** The chart gives it none. It stays
ClusterIP — port-forward to it, or put your own auth in front. Do not put it
behind a public Ingress and assume it is safe.

**Two shim defaults are stale upstream.** The chart still defaults
`shims.dockerize` and `shims.elasticsearchTool` to `true` for Temporal 1.29
compatibility, while shipping appVersion 1.31.2 — its own comments say to turn
them off at 1.30 and above. This module sets both false.

## Verified, and not

The generated values were rendered against chart 1.6.0 (`helm template`) and
checked for: both datastores on `postgres12` with the right database names, TLS
with host verification, the password absent from the ConfigMap and wired via
`SQL_PASSWORD` from the Secret, the schema Jobs present, the shims off, and the
service names behind `frontend_address` (`temporal-frontend:7233`) and
`web_address` (`temporal-web:8080`).

That is the values contract. It is **not** a working cluster: nothing here has
been applied against a real Kubernetes API or a real Postgres, because this
repository has no cloud credentials. What the render cannot tell you is whether
your database accepts `CREATE DATABASE` from this login, or how long schema
setup takes on your instance.
