# Temporal, three ways (D-DI11).
#
#   bundled      the chart's own auto-setup container. One process, no
#                persistence worth the name. Fine for an afternoon's
#                evaluation, wrong for anything else.
#
#   self_hosted  the official Temporal chart, state on the RDS instance this
#                stack already builds. The default here, and the only mode
#                that is both durable and free of a second vendor.
#
#   cloud        Temporal Cloud. ⚠️ NOT USABLE TODAY — the application cannot
#                authenticate to it. See below; this stack refuses the mode
#                rather than building a cluster that cannot reach its Temporal.

variable "temporal_mode" {
  description = "How Temporal is provided: bundled (demo only), self_hosted (official chart on this stack's Postgres), or cloud (Temporal Cloud — currently refused, see temporal.tf)."
  type        = string
  default     = "self_hosted"

  validation {
    condition     = contains(["bundled", "self_hosted", "cloud"], var.temporal_mode)
    error_message = "temporal_mode must be one of: bundled, self_hosted, cloud."
  }

  validation {
    # This is not a policy choice. `Client.connect()` in
    # packages/engine/tamtree_engine/temporal.py passes an address, a namespace
    # and a data converter — no `tls=`, no `api_key=`. Temporal Cloud requires
    # one or the other on every connection, and there is no setting that
    # supplies either: TAMTREE_TEMPORAL_* is an address and two namespace names.
    #
    # So a stack that wired this up would produce a healthy-looking cluster
    # whose every worker fails to connect. Refusing at plan time costs you five
    # minutes; discovering it after an apply costs considerably more.
    #
    # Lifting this needs a product change (TLS/API-key settings threaded into
    # the Temporal client), not a change here. It is on the referred-defects
    # list in the subproject handover.
    condition     = var.temporal_mode != "cloud"
    error_message = <<-EOT
      temporal_mode = "cloud" is not supported yet, and this is a hard block rather than a missing convenience.

      Temporal Cloud requires mTLS or an API key on every client connection. The application's Temporal client accepts neither — it connects with an address and a namespace only — so pointing it at a Cloud endpoint yields a cluster whose workers never connect and whose failure looks like a network problem.

      Use temporal_mode = "self_hosted" (the default), which puts a real Temporal on the Postgres instance this stack already builds. Track the Cloud blocker in docs/contributing/ship-it/deployment-review.md.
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
  description = "Replicas per Temporal server role. One is honest for the team band; the org band wants two so a node drain is not an outage."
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

  # Temporal's two databases live on the application's RDS instance. A second
  # instance would double the bill to hold data that is meaningless without the
  # first — but note they ARE separate databases with their own schemas, owned
  # and migrated by Temporal.
  db_host     = aws_db_instance.this.address
  db_port     = aws_db_instance.this.port
  db_user     = var.db_username
  db_password = random_password.db_owner.result

  # The parameter group sets rds.force_ssl, so this is not optional here even
  # if it were optional elsewhere.
  db_tls_enabled = true

  # RDS grants the master user CREATEDB, so Temporal can make its own.
  create_database = true

  num_history_shards = var.temporal_num_history_shards
  server_replicas    = var.temporal_server_replicas
  web_enabled        = var.temporal_web_enabled

  # Annotation-based scrape rather than ServiceMonitor: the Prometheus Operator
  # CRDs are not installed by this stack, and a ServiceMonitor without them
  # fails the release on an unknown kind.
  metrics_enabled         = true
  service_monitor_enabled = false
}

locals {
  # What the app, the workers, and the chart's namespace-creation Job connect
  # to. With bundled Temporal this stays empty and the chart addresses its own
  # in-cluster service.
  temporal_address = var.temporal_mode == "self_hosted" ? module.temporal[0].frontend_address : ""
}
