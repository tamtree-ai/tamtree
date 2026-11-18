variable "project_id" {
  description = "GCP project. Everything in this stack lives in it."
  type        = string
}

variable "name" {
  description = "Name prefix for every resource in this stack."
  type        = string
  default     = "tamtree"
}

variable "region" {
  description = "GCP region. Cloud SQL, Memorystore and the bucket all follow it — a mismatch sends database traffic across regions and onto the bill."
  type        = string
  default     = "europe-west4"
}

variable "zone" {
  description = "Zone for a zonal cluster. Ignored when regional = true."
  type        = string
  default     = "europe-west4-a"
}

variable "labels" {
  description = "Extra labels applied to the resources that take them."
  type        = map(string)
  default     = {}
}

# -- Network ------------------------------------------------------------------

variable "subnet_cidr" {
  description = "Primary range for the node subnet."
  type        = string
  default     = "10.44.0.0/20"
}

variable "pods_cidr" {
  description = "Secondary range for pod addresses. GKE gives each node a /24 out of this, so it runs out of nodes long before it runs out of pods — a /16 is 256 nodes."
  type        = string
  default     = "10.45.0.0/16"
}

variable "services_cidr" {
  description = "Secondary range for Service ClusterIPs."
  type        = string
  default     = "10.46.0.0/20"
}

# -- Cluster ------------------------------------------------------------------

variable "regional" {
  description = <<-EOT
    Spread the cluster across every zone in the region instead of pinning it to
    one.

    COST, in two parts — the second is the one that is easy to miss:

    1. The cluster management **fee** is $0.10/hr flat, identical for zonal,
       multi-zonal, regional and Autopilot. But GKE's **free tier** ($74.40/mo
       in credits per billing account) applies to **zonal and Autopilot
       clusters only**. So a regional cluster pays the full ~$73/mo that a
       first zonal cluster does not.
    2. Usually larger: `node_count` is **per zone**, so a regional cluster with
       node_count = 2 runs 6 nodes across 3 zones, not 2.

    See docs/self-hosting/size-and-cost/costs.md, where both are priced.

    What you buy: a control plane and nodes that survive a zone. On a zonal
    cluster, losing the zone loses the whole cluster, control plane included.
  EOT
  type        = bool
  default     = false
}

variable "kubernetes_version" {
  description = "GKE release channel version prefix, or empty to take whatever the channel offers. The chart declares kubeVersion >=1.27."
  type        = string
  default     = ""
}

variable "release_channel" {
  description = "GKE release channel: RAPID, REGULAR or STABLE. REGULAR is the default and is what most clusters should be on; STABLE trades new features for fewer surprises."
  type        = string
  default     = "REGULAR"

  validation {
    condition     = contains(["RAPID", "REGULAR", "STABLE"], var.release_channel)
    error_message = "release_channel must be RAPID, REGULAR or STABLE."
  }
}

variable "node_machine_type" {
  description = <<-EOT
    Machine type for the node pool. `e2-standard-2` is 2 vCPU / 8 GB.

    x86 by default, unlike the EKS stack's Graviton — not because arm is worse
    but because it is not everywhere. GCP's arm machine types (`t2a-*`,
    `c4a-*`) exist in a subset of regions, so an arm default would fail at plan
    time for anyone whose region lacks them, and the error would be about a
    machine type rather than about architecture.

    The published image is multi-arch, so arm works where it is offered and is
    meaningfully cheaper. Check first:

      gcloud compute machine-types list --filter="name~'^t2a' AND zone~'<region>'"

    Then set node_machine_type = "t2a-standard-2".
  EOT
  type        = string
  default     = "e2-standard-2"
}

variable "node_count" {
  description = "Nodes per zone. **Per zone**, so a regional cluster multiplies this by the number of zones in the region."
  type        = number
  default     = 2
}

variable "node_min_count" {
  description = "Autoscaling floor, per zone."
  type        = number
  default     = 2
}

variable "node_max_count" {
  description = "Autoscaling ceiling, per zone."
  type        = number
  default     = 5
}

variable "node_disk_size" {
  description = "GB of persistent disk per node."
  type        = number
  default     = 50
}

variable "node_disk_type" {
  description = "Node boot disk type. pd-balanced is the sensible default; pd-standard is cheaper and noticeably slower to pull images onto."
  type        = string
  default     = "pd-balanced"
}

variable "master_authorized_cidr" {
  description = "Source range allowed to reach the Kubernetes API. The default is everywhere — worth narrowing to your office or VPN, but note that with a private cluster and a narrow range, `tofu apply` itself must run from inside it."
  type        = string
  default     = "0.0.0.0/0"
}

# -- Database -----------------------------------------------------------------

variable "postgres_version" {
  description = "Cloud SQL PostgreSQL version. The app needs **pgvector >= 0.7** (HNSW indexes and `halfvec`); Cloud SQL ships a current pgvector on PostgreSQL 15 and above, and the extension is created by the migrations."
  type        = string
  default     = "POSTGRES_16"
}

variable "db_tier" {
  description = "Cloud SQL machine tier. db-custom-2-7680 is 2 vCPU / 7.5 GB and suits the team band; db-f1-micro is a toy and will not carry Temporal's history as well."
  type        = string
  default     = "db-custom-2-7680"
}

variable "db_disk_size" {
  description = "GB of Cloud SQL storage. Autoresize is on, so this is a floor."
  type        = number
  default     = 50
}

variable "db_availability_type" {
  description = <<-EOT
    ZONAL or REGIONAL.

    COST: REGIONAL roughly **doubles** the instance bill.

    What you buy: a synchronous standby in another zone and automatic failover
    in a minute or two, instead of restoring from a backup.
  EOT
  type        = string
  default     = "ZONAL"

  validation {
    condition     = contains(["ZONAL", "REGIONAL"], var.db_availability_type)
    error_message = "db_availability_type must be ZONAL or REGIONAL."
  }
}

variable "db_deletion_protection" {
  description = "Refuse to delete the database. On by default — see the teardown section of README.md for how to actually destroy a stack."
  type        = bool
  default     = true
}

variable "db_name" {
  description = "Application database name."
  type        = string
  default     = "tamtree"
}

variable "db_username" {
  description = "Cloud SQL owner user. The app's runtime roles are non-owner NOBYPASSRLS logins created by the chart's provision-roles Job (SEC-C1)."
  type        = string
  default     = "tamtree_owner"
}

# -- Cache --------------------------------------------------------------------

variable "redis_tier" {
  description = "Memorystore tier. BASIC is a single node with no replica, which is right for a cache and a lock; STANDARD_HA adds a replica and roughly doubles the cost."
  type        = string
  default     = "BASIC"
}

variable "redis_memory_gb" {
  description = "Memorystore capacity in GB. 1 is the minimum and is enough below the org band."
  type        = number
  default     = 1
}

# -- Object store -------------------------------------------------------------

variable "bucket_name" {
  description = "GCS bucket for run artefacts and uploads. Empty derives `<name>-objects-<project>`."
  type        = string
  default     = ""
}

variable "bucket_versioning" {
  description = "Keep every version of every object. Noncurrent versions are expired after 90 days by a lifecycle rule, or versioning becomes a bill that only grows."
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
  description = "Install ingress-nginx behind a regional external load balancer. ingress-nginx rather than GKE's own `gce` IngressClass, deliberately: the same Ingress objects and chart values then work on EKS and on a bare cluster."
  type        = bool
  default     = true
}

variable "ingress_nginx_version" {
  description = "ingress-nginx chart version."
  type        = string
  default     = "4.15.1"
}

variable "install_cert_manager" {
  description = "Install cert-manager and a Let's Encrypt ClusterIssuer. Off by default. With it off you must supply ingress_tls_secret yourself."
  type        = bool
  default     = false
}

variable "cert_manager_version" {
  description = "cert-manager chart version."
  type        = string
  default     = "v1.21.0"
}

variable "install_external_dns" {
  description = "Install external-dns so the Ingress hostname is written into Cloud DNS automatically. Off by default: it needs write access to your zone."
  type        = bool
  default     = false
}

variable "external_dns_version" {
  description = "external-dns chart version."
  type        = string
  default     = "1.21.1"
}

variable "acme_email" {
  description = "Let's Encrypt contact address. Required when install_cert_manager is true."
  type        = string
  default     = ""
}

variable "ingress_tls_secret" {
  description = "Name of the TLS Secret the Ingress presents. SEC-H3 refuses a plaintext Ingress."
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
  description = "Install the Tamtree chart. Set false to build only the infrastructure."
  type        = bool
  default     = true
}

variable "chart_repository" {
  description = "OCI registry holding the chart."
  type        = string
  default     = "oci://ghcr.io/tamtree-ai/tamtree/charts"
}

variable "chart_version" {
  description = "Chart version to install — pinned on purpose."
  type        = string
  default     = "0.1.0"
}

variable "image_repository" {
  description = "Image the chart runs."
  type        = string
  default     = "ghcr.io/tamtree-ai/tamtree"
}

variable "image_tag" {
  description = "Image tag. Empty uses the chart's appVersion."
  type        = string
  default     = ""
}

variable "root_key" {
  description = "TAMTREE_ROOT_KEY. Empty generates one — fine for a first install, wrong for anything you intend to restore from backup, because losing it makes every stored credential unreadable."
  type        = string
  default     = ""
  sensitive   = true
}

variable "jwt_secret" {
  description = "TAMTREE_JWT_SECRET. Empty generates one; rotating it logs everybody out and nothing worse."
  type        = string
  default     = ""
  sensitive   = true
}

variable "install_keda" {
  description = "Install KEDA so worker pools scale on Temporal task-queue backlog."
  type        = bool
  default     = true
}

variable "keda_version" {
  description = "KEDA chart version."
  type        = string
  default     = "2.20.1"
}

variable "preset" {
  description = "Which sizing preset from the chart to layer under the generated values: small, medium or large (docs/self-hosting/size-and-cost/sizing.md)."
  type        = string
  default     = "medium"

  validation {
    condition     = contains(["small", "medium", "large"], var.preset)
    error_message = "preset must be one of: small, medium, large."
  }
}

variable "extra_values" {
  description = "Raw chart values merged last, as a YAML string. Wins over everything generated here."
  type        = string
  default     = ""
}
