output "values" {
  description = "Chart values as a YAML string, ready for a helm_release `values` list. Sensitive: it carries four database URLs with passwords in them, plus the root key."
  value       = local.values
  sensitive   = true
}
