# Temporal, three ways (D-DI11) — the same three the EKS stack offers, with the
# same one refused. See stacks/aws-eks/temporal.tf for the full reasoning.

variable "temporal_mode" {
  description = "How Temporal is provided: bundled (demo only), self_hosted (official chart on this stack's Cloud SQL), or cloud (Temporal Cloud — currently refused, see below)."
  type        = string
  default     = "self_hosted"

  validation {
    condition     = contains(["bundled", "self_hosted", "cloud"], var.temporal_mode)
    error_message = "temporal_mode must be one of: bundled, self_hosted, cloud."
  }

  validation {
    condition     = var.temporal_mode != "cloud"
    error_message = <<-EOT
      temporal_mode = "cloud" is not supported yet, and this is a hard block rather than a missing convenience.

      Temporal Cloud requires mTLS or an API key on every client connection. The application's Temporal client accepts neither — `Client.connect()` in packages/engine/tamtree_engine/temporal.py takes an address, a namespace and a data converter — so pointing it at a Cloud endpoint yields a cluster whose workers never connect and whose failure looks like a network problem.

      Use temporal_mode = "self_hosted" (the default), which puts a real Temporal on the Cloud SQL instance this stack already builds.
    EOT
  }
}

variable "temporal_chart_version" {
  description = "Version of the official Temporal chart, used when temporal_mode = self_hosted."
  type        = string
  default     = "1.6.0"
}

variable "temporal_namespace" {
  description = "Kubernetes namespace for a self-hosted Temporal cluster."
  type        = string
  default     = "temporal"
}

variable "temporal_num_history_shards" {
  description = "History shards for a self-hosted cluster. Cannot be changed after the first deployment — see the module README."
  type        = number
  default     = 512
}

variable "temporal_server_replicas" {
  description = "Replicas per Temporal server role."
  type        = number
  default     = 1
}

variable "temporal_web_enabled" {
  description = "Install the Temporal Web UI. It has no authentication of its own — port-forward to it."
  type        = bool
  default     = true
}

module "temporal" {
  count  = var.temporal_mode == "self_hosted" ? 1 : 0
  source = "../../modules/temporal-selfhosted"

  namespace     = var.temporal_namespace
  chart_version = var.temporal_chart_version

  db_host     = google_sql_database_instance.this.private_ip_address
  db_port     = 5432
  db_user     = google_sql_user.owner.name
  db_password = random_password.db_owner.result

  # The instance is set to ENCRYPTED_ONLY, so this is not optional.
  db_tls_enabled = true

  # Cloud SQL's owner user is not a real superuser and its right to CREATE
  # DATABASE varies, so data.tf creates both databases explicitly and Temporal
  # only migrates their schemas.
  create_database = false

  num_history_shards = var.temporal_num_history_shards
  server_replicas    = var.temporal_server_replicas
  web_enabled        = var.temporal_web_enabled

  metrics_enabled         = true
  service_monitor_enabled = false

  depends_on = [
    google_sql_database.temporal,
    google_sql_database.temporal_visibility,
  ]
}

locals {
  temporal_address = var.temporal_mode == "self_hosted" ? module.temporal[0].frontend_address : ""
}
