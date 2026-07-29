output "cloud_init" {
  description = "Rendered cloud-config for the server's user-data. Sensitive: it carries every secret the install needs."
  value       = local.cloud_init
  sensitive   = true
}

output "url" {
  description = "Where the studio will answer once first boot completes."
  value       = "https://${var.domain}"
}

output "restic_password" {
  description = "Encrypts the restic repository. **Store this somewhere other than the state file** — without it the backups cannot be read."
  value       = random_password.restic.result
  sensitive   = true
}

output "grafana_password" {
  description = "Grafana admin password, for the monitoring profile if you enable it later."
  value       = random_password.grafana.result
  sensitive   = true
}

output "compose_profiles" {
  description = "Compose profiles first boot brings up, so a stack can echo it back to the operator."
  value       = local.compose_profiles
}
