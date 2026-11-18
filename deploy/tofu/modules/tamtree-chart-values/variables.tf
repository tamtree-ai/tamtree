# -- Identity -----------------------------------------------------------------

variable "domain" {
  description = "Public hostname the studio and webhooks are served from."
  type        = string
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

# -- Backing services ---------------------------------------------------------

variable "db_url_owner" {
  description = "Owner/admin connection URL. Runs migrations and owns the schema."
  type        = string
  sensitive   = true
}

variable "db_url_app" {
  description = "SEC-C1 runtime login for api/webhook (tamtree_app)."
  type        = string
  sensitive   = true
}

variable "db_url_engine" {
  description = "SEC-C1 runtime login for workers (tamtree_engine)."
  type        = string
  sensitive   = true
}

variable "db_url_threads" {
  description = "SEC-C1 runtime login for the ai-worker thread store (tamtree_threads)."
  type        = string
  sensitive   = true
}

variable "redis_url" {
  description = "redis:// or rediss:// URL."
  type        = string
}

variable "bucket" {
  description = "Object-store bucket name."
  type        = string
}

variable "region" {
  description = "Object-store region."
  type        = string
}

variable "object_store_endpoint" {
  description = "S3-compatible endpoint. Empty means real S3 or GCS-via-S3-interop, which is what selects virtual-hosted addressing in the client."
  type        = string
  default     = ""
}

# -- Secrets ------------------------------------------------------------------

variable "root_key" {
  description = "TAMTREE_ROOT_KEY."
  type        = string
  sensitive   = true
}

variable "jwt_secret" {
  description = "TAMTREE_JWT_SECRET."
  type        = string
  sensitive   = true
}

# -- Identity for the object store --------------------------------------------

variable "service_account_name" {
  description = "Name of the chart's ServiceAccount. Must match whatever the cloud's workload-identity binding names, or object access fails with a permission error rather than a missing-role one."
  type        = string
}

variable "service_account_annotations" {
  description = "Annotations binding the pod to a cloud identity — `eks.amazonaws.com/role-arn` on EKS, `iam.gke.io/gcp-service-account` on GKE."
  type        = map(string)
  default     = {}
}

variable "object_store_access_key" {
  description = <<-EOT
    S3 access key id. **Leave empty wherever you can.**

    Empty is the keyless posture: the pod authenticates through the identity
    annotated on its ServiceAccount, because the application passes nothing to
    boto3 and lets the default credential chain resolve one. Setting this puts
    an environment variable ABOVE the web identity token in that chain, which
    shadows the role rather than supplementing it.

    It is not always avoidable. GCS is reached over its S3-compatible XML API,
    which authenticates with HMAC keys and cannot use Workload Identity — so
    the GKE stack sets this and the EKS stack does not.
  EOT
  type        = string
  default     = ""
  sensitive   = true
}

variable "object_store_secret_key" {
  description = "S3 secret access key. Same reasoning as object_store_access_key."
  type        = string
  default     = ""
  sensitive   = true
}

# -- Temporal -----------------------------------------------------------------

variable "temporal_bundled" {
  description = "Run the chart's own single-container Temporal. Demo only."
  type        = bool
  default     = false
}

variable "temporal_address" {
  description = "host:port of an external Temporal frontend. Empty with temporal_bundled true; required otherwise."
  type        = string
  default     = ""
}

# -- Ingress ------------------------------------------------------------------

variable "ingress_enabled" {
  description = "Render the Ingress."
  type        = bool
  default     = true
}

variable "ingress_class" {
  description = "IngressClass name."
  type        = string
  default     = "nginx"
}

variable "ingress_annotations" {
  description = "Annotations on the Ingress."
  type        = map(string)
  default     = {}
}

variable "ingress_namespace" {
  description = "Namespace the ingress controller runs in. The chart's default-deny NetworkPolicy needs it, or the Ingress resolves and every request is dropped by policy."
  type        = string
  default     = "ingress-nginx"
}

variable "tls_secret" {
  description = "TLS Secret the Ingress presents. SEC-H3 refuses a plaintext Ingress."
  type        = string
  default     = "tamtree-tls"
}

# -- Scaling ------------------------------------------------------------------

variable "keda_enabled" {
  description = "Render the KEDA ScaledObjects. Requires KEDA installed in the cluster."
  type        = bool
  default     = true
}
