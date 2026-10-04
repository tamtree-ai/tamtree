# `aws-eks`

Tamtree on EKS with managed backing services: RDS PostgreSQL, ElastiCache
Redis, S3, and a Temporal cluster of your choosing.

```sh
cd deploy/tofu/stacks/aws-eks
cp terraform.tfvars.example terraform.tfvars   # domain at minimum
export AWS_PROFILE=my-profile
tofu init && tofu plan && tofu apply
```

Read [../../README.md](../../README.md) first. The short version: **state holds
every generated password and the root key in cleartext**, so encrypt it and put
the root key somewhere else as well.

## What it builds

| | |
|---|---|
| Network | VPC across 2 AZs, private + public subnets, one NAT gateway, an S3 gateway endpoint |
| Cluster | EKS, one managed node group on **Graviton (arm64)**, coredns / kube-proxy / VPC CNI / EBS CSI |
| Database | RDS PostgreSQL 16, encrypted, TLS enforced, 7 days of backups, deletion protection on |
| Cache | ElastiCache Redis, single node |
| Objects | Private, encrypted S3 bucket, reached through **IRSA — no access key exists** |
| Ingress | ingress-nginx behind an NLB; cert-manager and external-dns are opt-in |
| Scaling | KEDA, so worker pools scale on Temporal task-queue backlog |
| App | The chart from GHCR, pinned, on top of a sizing preset |

## The two-step first apply

This stack builds a cluster *and* installs things into it, so the Kubernetes and
Helm providers are configured from the cluster's own outputs. On a first apply
those are unknown until the cluster exists, and OpenTofu may refuse with an
unknown-provider-configuration error before it plans anything.

If that happens:

```sh
tofu apply -target=module.eks
tofu apply
```

This is a known shape of the problem, not a bug in this stack — it is why
`deploy_app` exists as a variable, and why teams who feel strongly about it run
the cluster and the workloads as two states.

## Temporal, three ways

`temporal_mode` picks one:

| Mode | What runs | Use it for |
|---|---|---|
| `self_hosted` *(default)* | The official Temporal chart, state on this stack's RDS | Everything real |
| `bundled` | The application chart's single-container auto-setup | An afternoon's evaluation |
| `cloud` | **Refused at plan time** | Nothing, yet — see below |

**`cloud` is blocked, and deliberately so.** Temporal Cloud requires mTLS or an
API key on every client connection. The application's Temporal client passes
neither — it connects with an address, a namespace and a data converter, and no
setting supplies a credential. Wiring the address up anyway would produce a
cluster that looks healthy and whose every worker fails to connect, so the stack
refuses the mode instead. Lifting this needs a change in the application, not
here.

**`self_hosted` puts Temporal's two databases on your RDS instance.** They are
separate databases with their own schemas, created and migrated by Temporal.
This matters for backups: P1 measured Temporal's database growing *faster than
the application's own* (5.76 MB per 1 000 runs), and a backup that dumps only
`tamtree` is not backing up your run history.

## Cost levers

Every one of these is a variable with the reasoning at its definition.

| Lever | Default | Cost of turning it on |
|---|---|---|
| `ha_nat` | off | +~$33/mo per extra NAT gateway |
| `db_multi_az` | off | Roughly doubles the RDS instance bill |
| `bucket_versioning` | off | Storage for noncurrent versions (expired at 90 days) |
| `node_instance_types` | `m7g.large` | x86 equivalents cost ~20% more for the same memory |
| `temporal_mode` | `self_hosted` | Server pods plus two databases on the existing instance |

`docs/self-hosting/size-and-cost/costs.md` prices these properly.

## Teardown

`tofu destroy` will **not** work first time, and that is intentional:

```sh
# RDS refuses to be deleted while deletion protection is on, and
# s3 refuses to be deleted while it holds objects. Pass both variables together:
# a second apply with only one of them turns the other guard back on.
tofu apply -var db_deletion_protection=false -var bucket_force_destroy=true

# Remove the ingress controller first so its load balancer does not outlive the network.
tofu destroy -target=helm_release.ingress_nginx
tofu destroy -var db_deletion_protection=false -var bucket_force_destroy=true
```

Both defaults exist because the alternative is a stack where a mistyped
workspace name deletes a production database. If the load balancer outlives the
destroy, it is because the Service that created it was removed after the VPC
depended on it — delete the `ingress-nginx` release first.

## Verified, and not

`tofu fmt`, `tofu validate` and `tflint` are clean, and the chart values this
stack generates are rendered against the real chart on every CI run
(`scripts/check_tofu_chart_values.py`) across all three presets — which catches
the failure mode a stack is most likely to have, a values key that no longer
exists.

**Nothing here has been applied.** This repository has no AWS account, so no
`plan` has ever run against a live API. Validation checks that the configuration
is internally consistent and that every module input exists; it cannot check
that an argument's *value* is one AWS accepts, that an instance class is offered
in your region, or that a provider's behaviour matches its schema. Expect your
first `plan` to be where you find those, and read it properly before applying.
