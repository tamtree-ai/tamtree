variable "release_name" {
  description = "Helm release name. Service names derive from it, so changing it changes the address the app connects to."
  type        = string
  default     = "temporal"
}

variable "namespace" {
  description = "Kubernetes namespace for the Temporal cluster."
  type        = string
  default     = "temporal"
}

variable "create_namespace" {
  description = "Create the namespace. Set false when something else owns it."
  type        = bool
  default     = true
}

variable "chart_version" {
  description = "Version of the official Temporal Helm chart (https://go.temporal.io/helm-charts). Pinned: an unpinned Temporal is a schema migration you did not schedule."
  type        = string
  default     = "1.6.0"
}

# -- Database -----------------------------------------------------------------
#
# Temporal keeps two SQL databases of its own — history/state and visibility.
# They go on the same managed instance as the application database because a
# second instance doubles the bill to hold data that is worthless without the
# first, but they are separate DATABASES with their own schemas, owned and
# migrated by Temporal rather than by us.

variable "db_host" {
  description = "Hostname of the Postgres instance Temporal stores its state in."
  type        = string
}

variable "db_port" {
  description = "Postgres port."
  type        = number
  default     = 5432
}

variable "db_user" {
  description = "Postgres login Temporal connects as. It needs CREATEDB when create_database is true, and ownership of both databases either way — Temporal runs its own schema migrations."
  type        = string
}

variable "db_password" {
  description = "Password for db_user. Written to a Kubernetes Secret in this namespace, never into the Helm release's values."
  type        = string
  sensitive   = true
}

variable "db_tls_enabled" {
  description = "Require TLS to Postgres. On by default: managed providers all offer it, and Temporal's connection carries the entire run history."
  type        = bool
  default     = true
}

variable "database_name" {
  description = "Temporal's main database (history, state, task queues)."
  type        = string
  default     = "temporal"
}

variable "visibility_database_name" {
  description = "Temporal's visibility database (the list-workflows index)."
  type        = string
  default     = "temporal_visibility"
}

variable "create_database" {
  description = "Let Temporal CREATE DATABASE for both of the above. Requires CREATEDB on db_user. Set false when your provider forbids it and you have created them by hand — DigitalOcean and some Cloud SQL configurations do."
  type        = bool
  default     = true
}

# -- Cluster shape ------------------------------------------------------------

variable "num_history_shards" {
  description = <<-EOT
    History shards. **This cannot be changed after the first deployment** —
    not by a Helm upgrade, not by editing config. Changing it on a live cluster
    corrupts task routing, so the only migration is a new cluster and a
    replay.

    512 is the chart default and is right for anything this stack sizes. Raise
    it only if you know you are heading for tens of thousands of concurrent
    workflows; the cost of a too-high value is more database rows, and the cost
    of a too-low one is a rebuild.
  EOT
  type        = number
  default     = 512
}

variable "server_replicas" {
  description = "Replicas for each Temporal server role (frontend, history, matching, worker)."
  type        = number
  default     = 1
}

variable "server_resources" {
  description = "Resource requests/limits for the Temporal server roles, as the chart's own structure."
  type        = any
  default = {
    requests = { cpu = "100m", memory = "256Mi" }
    limits   = { memory = "1Gi" }
  }
}

variable "web_enabled" {
  description = "Install the Temporal Web UI. Useful and it is NOT authenticated by this chart — leave it ClusterIP and port-forward, or put your own auth in front."
  type        = bool
  default     = true
}

variable "metrics_enabled" {
  description = "Emit Prometheus metrics from the server roles. Pairs with the P4 monitoring integration; harmless with nothing scraping."
  type        = bool
  default     = true
}

variable "service_monitor_enabled" {
  description = "Render ServiceMonitors for the server roles. Requires the Prometheus Operator CRDs to already exist — without them the release fails on an unknown kind."
  type        = bool
  default     = false
}

variable "use_helm_hooks" {
  description = <<-EOT
    Run the schema setup/update Jobs as Helm hooks.

    The chart's own guidance is to turn this OFF under Terraform, Flux and
    Rancher, and this module follows it. The trade is visible and worth
    knowing: with hooks, schema setup is ordered before the server starts; with
    them off the Jobs are ordinary resources and the server pods may start
    first, crash against an empty schema, and restart a few times before the
    Job finishes. That settles by itself. A release that reports success while
    the schema silently never ran does not.
  EOT
  type        = bool
  default     = false
}

variable "extra_values" {
  description = "Raw values merged last, as a YAML string."
  type        = string
  default     = ""
}
