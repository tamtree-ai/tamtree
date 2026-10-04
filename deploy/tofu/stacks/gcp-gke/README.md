# `gcp-gke`

Tamtree on GKE with managed backing services: Cloud SQL PostgreSQL,
Memorystore Redis, GCS, and a Temporal cluster of your choosing.

```sh
cd deploy/tofu/stacks/gcp-gke
cp terraform.tfvars.example terraform.tfvars   # project_id and domain at minimum
gcloud auth application-default login
tofu init && tofu plan && tofu apply
```

Enable the APIs once per project first, or the first apply fails one resource at
a time:

```sh
gcloud services enable container.googleapis.com sqladmin.googleapis.com \
  redis.googleapis.com servicenetworking.googleapis.com \
  iam.googleapis.com storage.googleapis.com
```

Read [../../README.md](../../README.md) before your first apply. The short
version: **state holds every generated password, the HMAC secret and the root
key in cleartext.**

## What it builds

| | |
|---|---|
| Network | VPC, one regional subnet with pod/service secondary ranges, Cloud NAT, private-services peering |
| Cluster | GKE (zonal by default), private nodes, Workload Identity, one autoscaling node pool |
| Database | Cloud SQL PostgreSQL 16, private IP, TLS enforced, PITR on, deletion protection on |
| Cache | Memorystore Redis, BASIC tier |
| Objects | GCS bucket, reached over the **S3-compatible XML API with an HMAC key** — see below |
| Ingress | ingress-nginx behind a regional load balancer; cert-manager and external-dns are opt-in |
| Scaling | KEDA |
| App | The chart from GHCR, pinned, on top of a sizing preset |

## The object store is the one place this differs from EKS

The EKS stack reaches S3 through IRSA with **no key anywhere**. This stack
cannot, and the reason is in the application rather than in GCP.

Tamtree's object store speaks **S3**: `boto3` is the only client in the tree and
there is no `google-cloud-storage` anywhere. GCS is reachable that way, over its
S3-compatible XML API — but that API authenticates with **HMAC keys**, an access
key id and a secret signed SigV4. Workload Identity issues OAuth tokens for
Google APIs; boto3 cannot present one and the XML API would not accept it.

So this stack creates one static credential: an HMAC key for a dedicated service
account with `objectAdmin` on exactly one bucket. Rotate it by tainting
`google_storage_hmac_key.objects`, applying, and rolling the release.

Workload Identity is still enabled and still bound to the app's ServiceAccount.
It grants nothing today — it is there because anything else you add (Secret
Manager, Cloud SQL proxy, your own workloads) will want it, and turning it on
later means recreating node pools.

If a keyless object store matters more than staying on GCP, the honest options
are pointing `config.objectStore` at real S3, or adding a GCS client to the
application.

## The two-step first apply

Same shape as the EKS stack. The Kubernetes and Helm providers are configured
from the cluster's own outputs, which are unknown until it exists. If OpenTofu
refuses with an unknown-provider-configuration error:

```sh
tofu apply -target=google_container_cluster.this
tofu apply
```

## Temporal, three ways

`temporal_mode` picks one: `self_hosted` (default, the official chart on this
stack's Cloud SQL), `bundled` (the chart's demo container), or `cloud` — which
is **refused at plan time**, because Temporal Cloud requires mTLS or an API key
and the application's Temporal client supports neither. See
[../aws-eks/README.md](../aws-eks/README.md) for the full reasoning; it is the
same block for the same reason.

One GCP-specific difference: this stack creates Temporal's two databases itself
(`google_sql_database`) rather than letting Temporal issue `CREATE DATABASE`.
Cloud SQL's owner user is not a real superuser and its right to create databases
varies, so being explicit beats "probably has CREATEDB".

**Temporal's databases live on your Cloud SQL instance and grow faster than the
application's own** (P1 measured 5.76 MB per 1 000 runs). A backup that dumps
only `tamtree` is not backing up your run history.

## Cost levers

| Lever | Default | What turning it on costs |
|---|---|---|
| `regional` | off | **Nodes multiply by zone count** — `node_count` is per zone. The control-plane *fee* is unchanged, but GKE's free tier is zonal-only, so a regional cluster also pays the ~$73/mo a first zonal cluster does not. |
| `db_availability_type` | `ZONAL` | `REGIONAL` roughly doubles the instance bill |
| `redis_tier` | `BASIC` | `STANDARD_HA` roughly doubles it |
| `node_machine_type` | `e2-standard-2` | arm (`t2a-*`) is cheaper where offered |
| `bucket_versioning` | off | Storage for noncurrent versions (expired at 90 days) |

`docs/self-hosting/size-and-cost/costs.md` prices these properly.

## Teardown

```sh
# Cloud SQL refuses to be deleted while deletion protection is on, and
# the bucket refuses to be deleted while it holds objects. Pass both variables together:
# a second apply with only one of them turns the other guard back on.
tofu apply -var db_deletion_protection=false -var bucket_force_destroy=true

# Remove the ingress controller first so its load balancer does not outlive the network.
tofu destroy -target=helm_release.ingress_nginx
tofu destroy -var db_deletion_protection=false -var bucket_force_destroy=true
```

If `destroy` hangs on the network, it is usually the private-services peering:
the Cloud SQL instance must be gone before the reserved range can be released.

## Verified, and not

`tofu fmt`, `tofu validate` and `tflint` are clean, and the chart values this
stack generates are rendered against the real chart on every CI run
(`scripts/check_tofu_chart_values.py`) — for **both** identity shapes, since the
EKS and GKE credential paths invert each other's invariant: EKS must emit no
`AWS_*` keys and GKE must emit them.

**Nothing here has been applied.** This repository has no GCP project, so no
`plan` has run against a live API. Validation checks internal consistency and
that every argument exists; it cannot check that a machine type is offered in
your zone, that an API is enabled, or that a quota allows the node pool. Expect
your first `plan` to be where those surface.
