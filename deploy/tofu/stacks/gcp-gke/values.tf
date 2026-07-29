# The chart values this stack hands the application.
#
# Same shared module as the EKS stack, so the two cannot drift apart. What
# differs is exactly two things, and both are consequences of the object store
# rather than of Kubernetes: GCS is addressed through an S3-compatible endpoint,
# and it authenticates with an HMAC key instead of a workload identity
# (data.tf explains why).

module "chart_values" {
  source = "../../modules/tamtree-chart-values"

  domain           = var.domain
  image_repository = var.image_repository
  image_tag        = var.image_tag

  db_url_owner   = local.db_url[var.db_username]
  db_url_app     = local.db_url["tamtree_app"]
  db_url_engine  = local.db_url["tamtree_engine"]
  db_url_threads = local.db_url["tamtree_threads"]
  redis_url      = local.redis_url

  bucket = google_storage_bucket.objects.name
  region = var.region

  # GCS's S3-compatible XML API. Setting an endpoint is also what switches the
  # client to path-style addressing, which this API requires.
  object_store_endpoint   = "https://storage.googleapis.com"
  object_store_access_key = google_storage_hmac_key.objects.access_id
  object_store_secret_key = google_storage_hmac_key.objects.secret

  root_key   = local.root_key
  jwt_secret = local.jwt_secret

  service_account_name = local.service_account_name

  # Bound but not load-bearing for the bucket — see data.tf. It is here so any
  # future Google API access has an identity to use.
  service_account_annotations = {
    "iam.gke.io/gcp-service-account" = google_service_account.app.email
  }

  temporal_bundled = var.temporal_mode == "bundled"
  temporal_address = local.temporal_address

  ingress_enabled   = var.install_ingress_nginx
  ingress_namespace = local.ingress_namespace
  tls_secret        = var.ingress_tls_secret

  ingress_annotations = merge(
    { "nginx.ingress.kubernetes.io/proxy-body-size" = "64m" },
    var.install_cert_manager ? { "cert-manager.io/cluster-issuer" = "letsencrypt" } : {},
  )

  keda_enabled = var.install_keda
}
