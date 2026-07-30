# The chart values this stack hands the application.
#
# The shape lives in a shared module so EKS and GKE cannot drift apart, and so
# `scripts/check_tofu_chart_values.py` can render it against the real chart with
# no AWS account. Everything AWS-specific is in the arguments below — which, on
# the identity axis, is exactly one annotation.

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

  bucket = aws_s3_bucket.objects.id
  region = var.region

  root_key   = local.root_key
  jwt_secret = local.jwt_secret

  service_account_name = local.service_account_name

  # IRSA, and nothing else. No access key exists for this role.
  service_account_annotations = {
    "eks.amazonaws.com/role-arn" = module.app_irsa.arn
  }

  temporal_bundled = var.temporal_mode == "bundled"
  temporal_address = local.temporal_address

  ingress_enabled   = var.install_ingress_nginx
  ingress_namespace = local.ingress_namespace
  tls_secret        = var.ingress_tls_secret

  ingress_annotations = merge(
    # Runs can carry file uploads; nginx's 1 MB default body limit rejects them
    # with a 413 that reads as an application bug.
    { "nginx.ingress.kubernetes.io/proxy-body-size" = "64m" },
    var.install_cert_manager ? { "cert-manager.io/cluster-issuer" = "letsencrypt" } : {},
  )

  keda_enabled = var.install_keda
}
