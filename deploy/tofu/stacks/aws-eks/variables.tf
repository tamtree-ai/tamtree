variable "name" {
  description = "Name prefix for every resource in this stack."
  type        = string
  default     = "tamtree"
}

variable "region" {
  description = "AWS region. Everything in this stack lives in it — putting the bucket somewhere else means cross-region transfer charges on every object a run writes."
  type        = string
  default     = "eu-central-1"
}

variable "tags" {
  description = "Extra tags applied to every taggable resource."
  type        = map(string)
  default     = {}
}

# -- Network ------------------------------------------------------------------

variable "vpc_cidr" {
  description = "CIDR for the VPC. /16 leaves room for the per-AZ /20 subnets carved out of it."
  type        = string
  default     = "10.42.0.0/16"
}

variable "az_count" {
  description = "How many availability zones to spread across. Two is the floor for a managed node group that survives an AZ; three is what EKS documentation assumes."
  type        = number
  default     = 2

  validation {
    condition     = var.az_count >= 2 && var.az_count <= 4
    error_message = "az_count must be between 2 and 4 — one AZ is not a cluster, and past four the subnet carving in network.tf runs out of the /16."
  }
}

variable "ha_nat" {
  description = <<-EOT
    One NAT gateway per AZ instead of one shared by all of them.

    COST: +~$33/mo per extra NAT gateway before data processing (2 AZs ⇒ +~$33,
    3 ⇒ +~$66) — see docs/self-hosting/size-and-cost/costs.md.

    What you buy: with a single NAT, losing its AZ costs every other AZ's
    *outbound* internet (model provider calls, image pulls, webhooks out) even
    though those nodes are healthy. Inbound traffic and in-cluster work carry
    on. For a production tier this is worth the money; for an evaluation it is
    not.
  EOT
  type        = bool
  default     = false
}

# -- Cluster ------------------------------------------------------------------

variable "kubernetes_version" {
  description = "EKS control-plane version. The chart declares kubeVersion >=1.27."
  type        = string
  default     = "1.33"
}

variable "cluster_endpoint_public_access" {
  description = "Expose the Kubernetes API to the internet. Leave true unless you have a bastion or VPN into the VPC — with it false, `tofu apply` itself cannot reach the API server, and neither can the Helm provider."
  type        = bool
  default     = true
}

variable "cluster_public_access_cidrs" {
  description = "Source ranges allowed to reach the public API endpoint. The default is everywhere, which is EKS's own default and is worth narrowing to your office or VPN."
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "node_instance_types" {
  description = <<-EOT
    Instance types for the managed node group.

    Graviton (arm64) by default: `m7g.large` is ~20% cheaper than `m6i.large`
    for the same 2 vCPU / 8 GB, and memory is what sizes this product. The
    published image is multi-arch (release.yml builds amd64 + arm64), so this
    is a supported path rather than a gamble.

    Switching to x86 means changing `node_ami_type` as well — the two have to
    agree or the nodes come up unable to run the image.
  EOT
  type        = list(string)
  default     = ["m7g.large"]
}

variable "node_ami_type" {
  description = "EKS AMI family. Must match the architecture of node_instance_types: AL2023_ARM_64_STANDARD for Graviton, AL2023_x86_64_STANDARD for Intel/AMD."
  type        = string
  default     = "AL2023_ARM_64_STANDARD"

  validation {
    condition     = can(regex("^AL2023_(ARM_64|x86_64)_STANDARD$", var.node_ami_type))
    error_message = "node_ami_type must be AL2023_ARM_64_STANDARD or AL2023_x86_64_STANDARD."
  }
}

variable "node_min_size" {
  description = "Floor for the managed node group. Two keeps the medium preset's PodDisruptionBudgets satisfiable during a node replacement."
  type        = number
  default     = 2
}

variable "node_max_size" {
  description = "Ceiling for the managed node group. KEDA scales worker pods; nothing in this stack scales nodes unless you install Karpenter or the cluster autoscaler, so this is a bound, not a policy."
  type        = number
  default     = 5
}

variable "node_desired_size" {
  description = "Initial node count. Ignored after creation — the group's own scaling owns it from then on."
  type        = number
  default     = 2
}

variable "extra_node_groups" {
  description = <<-EOT
    Additional managed node groups, merged with the `default` one.

    The extension point the saas-reference stack builds tiered pools on:
    tainted node groups per tenant tier, so a dedicated tenant's workers land on
    nodes nobody else shares. Shaped exactly like the upstream module's
    `eks_managed_node_groups` entries.
  EOT
  type        = any
  default     = {}
}

variable "node_disk_size" {
  description = "GB of EBS per node. The image is ~230 MB compressed but layers, logs and the emptyDir scratch volumes share this disk."
  type        = number
  default     = 50
}

# -- Database -----------------------------------------------------------------

variable "postgres_version" {
  description = <<-EOT
    RDS PostgreSQL engine version.

    A major-version-only string lets RDS pick the current minor, which is what
    you want here: the app needs **pgvector >= 0.7** (it builds HNSW indexes and
    uses `halfvec` for high-dimension embeddings), and older 16.x minors ship
    pgvector 0.5. Pinning an exact old minor is how you get a database that
    accepts the extension and then fails the migration.

    Contrary to a common assumption, pgvector on RDS needs no
    `shared_preload_libraries` entry — `CREATE EXTENSION vector` is enough, and
    the migrations issue it. Check what your region actually offers with:

      aws rds describe-db-engine-versions --engine postgres \
        --engine-version 16 --region <region> \
        --query 'DBEngineVersions[].SupportedExtensions[?Name==`vector`]'
  EOT
  type        = string
  default     = "16"
}

variable "db_instance_class" {
  description = "RDS instance class. db.t4g.medium (2 vCPU / 4 GB, Graviton) suits the team band; the org band wants db.m7g.large or better."
  type        = string
  default     = "db.t4g.medium"
}

variable "db_allocated_storage" {
  description = "GB of RDS storage. Growth measured at ~13.7 MB per 1 000 runs (docs/self-hosting/size-and-cost/sizing.md), so this is mostly headroom for Temporal history when temporal_mode = self_hosted."
  type        = number
  default     = 50
}

variable "db_max_allocated_storage" {
  description = "Upper bound for RDS storage autoscaling. Set equal to db_allocated_storage to switch autoscaling off."
  type        = number
  default     = 200
}

variable "db_multi_az" {
  description = <<-EOT
    Synchronous standby in a second AZ with automatic failover.

    COST: roughly **doubles** the instance bill (a db.t4g.medium goes from
    ~$50/mo to ~$100/mo) — see docs/self-hosting/size-and-cost/costs.md.

    What you buy: failover in a minute or two instead of a restore. Without it
    an AZ failure means recovering from an automated backup, which for this
    workload is tens of minutes and loses everything since the last snapshot up
    to the 5-minute PITR window.
  EOT
  type        = bool
  default     = false
}

variable "db_backup_retention_days" {
  description = "Automated-backup retention. Non-zero is what enables point-in-time recovery at all; zero disables backups entirely and should never be used outside a scratch cluster."
  type        = number
  default     = 7
}

variable "db_deletion_protection" {
  description = "Refuse to delete the database. On by default and worth leaving on — see the teardown section of README.md for how to actually destroy a stack."
  type        = bool
  default     = true
}

variable "db_name" {
  description = "Application database name on the RDS instance."
  type        = string
  default     = "tamtree"
}

variable "db_username" {
  description = "RDS master user. The app's runtime roles are non-owner NOBYPASSRLS logins created by the chart's provision-roles Job (SEC-C1); this account owns the schema and runs migrations."
  type        = string
  default     = "tamtree_owner"
}

# -- Cache --------------------------------------------------------------------

variable "cache_node_type" {
  description = "ElastiCache node type. Redis here is a cache and a lock, not a datastore — cache.t4g.micro is honestly enough below the org band."
  type        = string
  default     = "cache.t4g.micro"
}

variable "cache_engine_version" {
  description = "ElastiCache Redis engine version."
  type        = string
  default     = "7.1"
}

# -- Object store -------------------------------------------------------------

variable "bucket_name" {
  description = "S3 bucket for run artefacts and uploads. Empty derives `<name>-objects-<account-id>`, which is unique without you having to think about it."
  type        = string
  default     = ""
}

variable "bucket_versioning" {
  description = "Keep every version of every object. This is the enterprise tier's answer to ransomware and to a bad flow overwriting its own outputs (P3); it also means deletes cost storage until a lifecycle rule expires them."
  type        = bool
  default     = false
}

variable "bucket_force_destroy" {
  description = "Let `tofu destroy` empty the bucket first. Off by default: an object store full of customer artefacts should not disappear because someone destroyed the wrong stack."
  type        = bool
  default     = false
}

# -- Ingress, DNS, TLS --------------------------------------------------------

variable "install_ingress_nginx" {
  description = <<-EOT
    Install ingress-nginx and let it provision a Network Load Balancer.

    ingress-nginx rather than the AWS Load Balancer Controller, deliberately:
    the same Ingress objects and the same chart values then work on GKE and on
    a bare cluster. AWS LBC is the better AWS-native choice — target-group
    binding straight to pod IPs, ALB features — and if you are all-in on AWS it
    is worth swapping in. This stack optimises for one Kubernetes story across
    providers.
  EOT
  type        = bool
  default     = true
}

variable "ingress_nginx_version" {
  description = "ingress-nginx chart version."
  type        = string
  default     = "4.15.1"
}

variable "install_cert_manager" {
  description = "Install cert-manager and a Let's Encrypt ClusterIssuer. Off by default — plenty of operators terminate TLS at an ACM certificate on the load balancer, or already run cert-manager cluster-wide. With this off you must supply ingress_tls_secret yourself."
  type        = bool
  default     = false
}

variable "cert_manager_version" {
  description = "cert-manager chart version."
  type        = string
  default     = "v1.21.0"
}

variable "install_external_dns" {
  description = "Install external-dns so the Ingress hostname is written into Route 53 automatically. Off by default: it needs write access to your zone, which is a bigger grant than most people want from a first apply."
  type        = bool
  default     = false
}

variable "external_dns_version" {
  description = "external-dns chart version."
  type        = string
  default     = "1.21.1"
}

variable "route53_zone_id" {
  description = "Hosted zone external-dns may write to. Required when install_external_dns is true; the IAM policy is scoped to this zone alone."
  type        = string
  default     = ""
}

variable "acme_email" {
  description = "Let's Encrypt contact address. Required when install_cert_manager is true."
  type        = string
  default     = ""
}

variable "ingress_tls_secret" {
  description = "Name of the TLS Secret the Ingress presents. With cert-manager on, this is the Secret it fills in; with it off, create the Secret yourself before the app is reachable (SEC-H3 refuses a plaintext Ingress)."
  type        = string
  default     = "tamtree-tls"
}

# -- Application --------------------------------------------------------------

variable "domain" {
  description = "Public hostname for the studio and webhooks."
  type        = string
}

variable "namespace" {
  description = "Kubernetes namespace for the app."
  type        = string
  default     = "tamtree"
}

variable "deploy_app" {
  description = "Install the Tamtree chart. Set false to build only the infrastructure — useful on a first apply if the provider chicken-and-egg described in versions.tf bites, and for a cluster whose apps are managed by Argo CD or Flux instead."
  type        = bool
  default     = true
}

variable "chart_repository" {
  description = "OCI registry holding the chart. release.yml pushes it here on every tagged release."
  type        = string
  default     = "oci://ghcr.io/tamtree-ai/tamtree/charts"
}

variable "chart_version" {
  description = "Chart version to install — pinned on purpose. An unpinned chart means the next apply can roll out a different application than the one you reviewed."
  type        = string
  default     = "0.1.0"
}

variable "image_repository" {
  description = "Image the chart runs. Must be multi-arch if node_ami_type is arm64."
  type        = string
  default     = "ghcr.io/tamtree-ai/tamtree"
}

variable "image_tag" {
  description = "Image tag. Empty uses the chart's appVersion, which is the version the chart was released with and is usually what you want."
  type        = string
  default     = ""
}

variable "root_key" {
  description = "TAMTREE_ROOT_KEY — the key every workspace secret is sealed with. Empty generates one, which is fine for a first install and wrong for anything you intend to restore from backup: losing it makes every stored credential unreadable. Generate with `openssl rand -base64 32` and keep it somewhere other than this state file."
  type        = string
  default     = ""
  sensitive   = true
}

variable "jwt_secret" {
  description = "TAMTREE_JWT_SECRET — signs session tokens. Empty generates one; rotating it logs everybody out and nothing worse."
  type        = string
  default     = ""
  sensitive   = true
}

variable "install_keda" {
  description = "Install KEDA so worker pools scale on Temporal task-queue backlog. With this off the chart's ScaledObjects are not rendered and worker replicas stay at their static count."
  type        = bool
  default     = true
}

variable "keda_version" {
  description = "KEDA chart version."
  type        = string
  default     = "2.20.1"
}

variable "preset" {
  description = "Which sizing preset from the chart to layer under the generated values: small, medium or large (docs/self-hosting/size-and-cost/sizing.md). medium is the team band and matches this stack's defaults."
  type        = string
  default     = "medium"

  validation {
    condition     = contains(["small", "medium", "large"], var.preset)
    error_message = "preset must be one of: small, medium, large."
  }
}

variable "extra_values" {
  description = "Raw chart values merged last, as a YAML string. The escape hatch for anything this stack does not model — it wins over everything generated here."
  type        = string
  default     = ""
}
