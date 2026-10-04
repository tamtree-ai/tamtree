output "cluster_name" {
  description = "GKE cluster name."
  value       = google_container_cluster.this.name
}

output "kubeconfig_command" {
  description = "Point kubectl at the cluster."
  value       = "gcloud container clusters get-credentials ${google_container_cluster.this.name} --${var.regional ? "region" : "zone"} ${google_container_cluster.this.location} --project ${var.project_id}"
}

output "url" {
  description = "Where the studio answers, once DNS points at the load balancer and the certificate is issued."
  value       = "https://${var.domain}"
}

output "load_balancer_ip_command" {
  description = "The load balancer's address is assigned by GCP after the Service is created, so it is not a Terraform value. This reads it."
  value       = var.install_ingress_nginx ? "kubectl -n ${local.ingress_namespace} get svc ingress-nginx-controller -o jsonpath='{.status.loadBalancer.ingress[0].ip}'" : "ingress-nginx is not installed by this stack"
}

output "database_private_ip" {
  description = "Cloud SQL private address. Reachable from inside the VPC only."
  value       = google_sql_database_instance.this.private_ip_address
}

output "redis_host" {
  description = "Memorystore address. Reachable from inside the VPC only."
  value       = google_redis_instance.this.host
}

output "bucket" {
  description = "GCS bucket, reached over the S3-compatible XML API."
  value       = google_storage_bucket.objects.name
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
  description = "Cloud SQL owner password. Also in state; this output exists so you can put it in a password manager without reading state."
  value       = random_password.db_owner.result
  sensitive   = true
}

output "object_store_access_key" {
  description = "HMAC access key id for the bucket. The one static credential this stack creates — see data.tf for why GCS needs it."
  value       = google_storage_hmac_key.objects.access_id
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
         gcloud container clusters get-credentials ${google_container_cluster.this.name} \
           --${var.regional ? "region" : "zone"} ${google_container_cluster.this.location} --project ${var.project_id}

    2. Read the load balancer's address and put it in DNS as an A record for
       ${var.domain} (this stack does not manage DNS unless install_external_dns
       is on):
         kubectl -n ${local.ingress_namespace} get svc ingress-nginx-controller \
           -o jsonpath='{.status.loadBalancer.ingress[0].ip}'

    ${var.install_cert_manager ? "3. Apply the ClusterIssuer once — cert-manager's CRDs have to exist first, which is why this stack does not:\n         tofu output -raw cluster_issuer_manifest | kubectl apply -f -" : "3. Create the TLS Secret `${var.ingress_tls_secret}` in namespace ${var.namespace}. The Ingress will not serve without it (SEC-H3 refuses plaintext), and install_cert_manager is off."}

    4. Save the root key outside this state file:
         tofu output -raw root_key

    5. Open https://${var.domain}, register the first workspace, then set
       config allowWorkspaceCreate=false.

    ⚠️ The object store uses a static HMAC key, not Workload Identity. That is
       forced by the application speaking S3 rather than GCS — see data.tf.
       Rotate it by tainting google_storage_hmac_key.objects, applying, and
       rolling the release.

    ${var.temporal_mode == "bundled" ? "⚠️ temporal_mode = \"bundled\" runs Temporal's single-container auto-setup image. It is a demo artefact. Move to self_hosted before anything you care about runs on it." : "Temporal is self-hosted at ${local.temporal_address}. Its two databases live on the same Cloud SQL instance as the application's and are NOT covered by anything that dumps only `${var.db_name}` — see docs/self-hosting/keep-it-running/backup-restore.md."}
    ${var.db_availability_type == "REGIONAL" ? "Cloud SQL is REGIONAL." : "⚠️ Cloud SQL is ZONAL: a zone failure means restoring from backup, not failing over. db_availability_type = \"REGIONAL\" is the fix and roughly doubles the instance cost."}
    ${var.regional ? "The cluster is regional. Remember node_count is PER ZONE." : "⚠️ The cluster is zonal: losing ${var.zone} loses the control plane and every node with it."}
    ${var.bucket_versioning ? "Bucket versioning is on; noncurrent versions expire after 90 days." : "⚠️ Bucket versioning is off: an overwritten or deleted object is gone."}
  EOT
}
