output "cluster_name" {
  description = "EKS cluster name."
  value       = module.eks.cluster_name
}

# Exposed so a stack that *extends* this one (saas-reference) can configure its
# own Kubernetes provider against the cluster this one builds, rather than
# duplicating the cluster.
output "cluster_endpoint" {
  description = "Kubernetes API endpoint."
  value       = module.eks.cluster_endpoint
}

output "cluster_certificate_authority_data" {
  description = "Base64 CA bundle for the API server."
  value       = module.eks.cluster_certificate_authority_data
}

output "kubeconfig_command" {
  description = "Point kubectl at the cluster."
  value       = "aws eks update-kubeconfig --name ${module.eks.cluster_name} --region ${var.region}"
}

output "url" {
  description = "Where the studio answers, once DNS points at the load balancer and the certificate is issued."
  value       = "https://${var.domain}"
}

output "load_balancer_hostname_command" {
  description = "The NLB's hostname is assigned by AWS after the Service is created, so it is not a Terraform value. This reads it."
  value       = var.install_ingress_nginx ? "kubectl -n ${local.ingress_namespace} get svc ingress-nginx-controller -o jsonpath='{.status.loadBalancer.ingress[0].hostname}'" : "ingress-nginx is not installed by this stack"
}

output "database_endpoint" {
  description = "RDS endpoint. Reachable from inside the VPC only."
  value       = aws_db_instance.this.address
}

output "redis_endpoint" {
  description = "ElastiCache endpoint. Reachable from inside the VPC only."
  value       = aws_elasticache_cluster.this.cache_nodes[0].address
}

output "bucket" {
  description = "S3 bucket the app reads and writes through its IRSA role."
  value       = aws_s3_bucket.objects.id
}

output "app_role_arn" {
  description = "The role the app assumes for S3. No access key exists for it."
  value       = module.app_irsa.arn
}

output "temporal_address" {
  description = "What the app connects to for Temporal, when this stack provides it."
  value       = local.temporal_address != "" ? local.temporal_address : "bundled in the application chart (demo only)"
}

output "cluster_issuer_manifest" {
  description = "ClusterIssuer to apply once, after cert-manager is up: `tofu output -raw cluster_issuer_manifest | kubectl apply -f -`. Not applied by this stack — see the comment in app.tf."
  value       = var.install_cert_manager ? local.cluster_issuer_manifest : ""
}

output "database_password" {
  description = "RDS master password. Also in state; this output exists so you can put it in a password manager without reading state."
  value       = random_password.db_owner.result
  sensitive   = true
}

output "root_key" {
  description = "TAMTREE_ROOT_KEY — every workspace secret is sealed with it. SAVE THIS SOMEWHERE OTHER THAN STATE: without it, a restored backup's stored credentials are unreadable."
  value       = local.root_key
  sensitive   = true
}

output "next_steps" {
  description = "What to do now, in order."
  value       = <<-EOT
    1. Point kubectl at the cluster:
         aws eks update-kubeconfig --name ${module.eks.cluster_name} --region ${var.region}

    2. Read the load balancer's hostname and put it in DNS as a CNAME for
       ${var.domain} (this stack does not manage DNS unless install_external_dns
       is on):
         kubectl -n ${local.ingress_namespace} get svc ingress-nginx-controller \
           -o jsonpath='{.status.loadBalancer.ingress[0].hostname}'

    ${var.install_cert_manager ? "3. Apply the ClusterIssuer once — cert-manager's CRDs have to exist first, which is why this stack does not:\n         tofu output -raw cluster_issuer_manifest | kubectl apply -f -" : "3. Create the TLS Secret `${var.ingress_tls_secret}` in namespace ${var.namespace}. The Ingress will not serve without it (SEC-H3 refuses plaintext), and install_cert_manager is off."}

    4. Save the root key outside this state file:
         tofu output -raw root_key

    5. Open https://${var.domain}, register the first workspace, then set
       config allowWorkspaceCreate=false.

    ${var.temporal_mode == "bundled" ? "⚠️ temporal_mode = \"bundled\" runs Temporal's single-container auto-setup image. It is a demo artefact: no durability worth the name and no upgrade path. Move to self_hosted before anything you care about runs on it." : "Temporal is self-hosted at ${local.temporal_address}. Its two databases live on the same RDS instance as the application's and are NOT covered by anything that dumps only `${var.db_name}` — see docs/self-hosting/keep-it-running/backup-restore.md."}
    ${var.db_multi_az ? "RDS is Multi-AZ." : "⚠️ RDS is single-AZ: an AZ failure means restoring from backup, not failing over. db_multi_az = true is the fix and roughly doubles the instance cost."}
    ${var.bucket_versioning ? "Bucket versioning is on; noncurrent versions expire after 90 days." : "⚠️ Bucket versioning is off: an overwritten or deleted object is gone."}
  EOT
}
