output "frontend_address" {
  description = "host:port for TAMTREE_TEMPORAL_ADDRESS — what the app, the workers and the chart's namespace-creation Job all connect to."
  value       = "${local.frontend_service}.${local.namespace}.svc.cluster.local:7233"
}

output "namespace" {
  description = "Kubernetes namespace the cluster runs in."
  value       = local.namespace
}

output "web_address" {
  description = "In-cluster address of the Temporal Web UI, when it was installed. It has no authentication of its own — port-forward to it rather than exposing it."
  value       = var.web_enabled ? "${var.release_name}-web.${local.namespace}.svc.cluster.local:8080" : null
}

output "databases" {
  description = "The two databases Temporal owns on the caller's Postgres instance. Whoever backs that instance up needs to know these exist — they are not the application database and are not covered by anything that only dumps it."
  value = {
    default    = var.database_name
    visibility = var.visibility_database_name
  }
}
