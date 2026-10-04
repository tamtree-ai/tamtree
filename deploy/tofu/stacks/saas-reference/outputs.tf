output "cluster_name" {
  description = "The cluster the base stack built."
  value       = module.base.cluster_name
}

output "url" {
  description = "Where the hosted data plane would answer."
  value       = module.base.url
}

output "priority_classes" {
  description = "Cluster-scoped PriorityClasses this stack adds, highest first. They are what decides who loses when the cluster is full."
  value = {
    system    = kubernetes_priority_class_v1.system.metadata[0].name
    dedicated = kubernetes_priority_class_v1.dedicated.metadata[0].name
    pooled    = kubernetes_priority_class_v1.pooled.metadata[0].name
  }
}

output "tier_node_selectors" {
  description = "How a workload is placed on a tier. A pod without the matching toleration cannot land on these nodes at all."
  value = {
    pooled    = { "tamtree.io/tier" = "pooled" }
    dedicated = { "tamtree.io/tier" = "dedicated" }
  }
}

output "reference_only" {
  description = "Read this before doing anything with this stack."
  value       = <<-EOT
    Reference architecture — not a supported product. Validate-only; never
    applied by CI.

    This stack has never been applied by anyone. It exists to be read alongside
    docs/self-hosting/advanced/saas-reference.md and to be checked by `tofu validate`, so that the
    design document's claims are at least expressible as infrastructure.

    Two things it does NOT deliver, both by design:

    1. The dedicated tier's mechanism. Tainted nodes are here; the routing that
       sends one tenant's runs to them is DP-T, which is planned and unstarted.
       Without it these nodes are capacity with nothing addressed to them.

    2. Anything behind the ee/ boundary — billing, entitlements, org hierarchy,
       the admin console, tenant lifecycle. This is a data plane.
  EOT
}
