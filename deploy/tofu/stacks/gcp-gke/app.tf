# Cluster add-ons and the application release.

resource "random_password" "root_key" {
  length  = 32
  special = false
}

resource "random_password" "jwt_secret" {
  length  = 32
  special = false
}

locals {
  root_key   = var.root_key != "" ? var.root_key : random_password.root_key.result
  jwt_secret = var.jwt_secret != "" ? var.jwt_secret : random_password.jwt_secret.result

  db_host = google_sql_database_instance.this.private_ip_address

  # SEC-C1: the owner runs migrations; api/webhook, workers and the thread store
  # each connect as their own non-owner NOBYPASSRLS login so Row-Level Security
  # enforces tenant isolation. The chart's provision-roles Job mints the three
  # logins from these URLs.
  #
  # ssl=require on every one: the instance is ENCRYPTED_ONLY and asyncpg does
  # not negotiate TLS by default.
  db_url = { for role, password in {
    (var.db_username) = random_password.db_owner.result
    tamtree_app       = random_password.db_app.result
    tamtree_engine    = random_password.db_engine.result
    tamtree_threads   = random_password.db_threads.result
    } : role => "postgresql+asyncpg://${role}:${password}@${local.db_host}:5432/${var.db_name}?ssl=require"
  }

  redis_url = "redis://${google_redis_instance.this.host}:${google_redis_instance.this.port}/0"

  ingress_namespace = "ingress-nginx"

  # Emitted rather than applied: a ClusterIssuer is an instance of a CRD that
  # cert-manager installs, so `kubernetes_manifest` — which reads the API
  # server's schema at PLAN time — fails against a cluster that does not exist
  # yet. One `kubectl apply` beats a resource that cannot plan.
  cluster_issuer_manifest = yamlencode({
    apiVersion = "cert-manager.io/v1"
    kind       = "ClusterIssuer"
    metadata   = { name = "letsencrypt" }
    spec = {
      acme = {
        server              = "https://acme-v02.api.letsencrypt.org/directory"
        email               = var.acme_email
        privateKeySecretRef = { name = "letsencrypt-account-key" }
        solvers = [{
          http01 = { ingress = { ingressClassName = "nginx" } }
        }]
      }
    }
  })
}

# -- Namespace ----------------------------------------------------------------

resource "kubernetes_namespace" "app" {
  metadata {
    name = var.namespace
    labels = {
      "app.kubernetes.io/managed-by" = "opentofu"
    }
  }
}

# -- Ingress controller -------------------------------------------------------

resource "helm_release" "ingress_nginx" {
  count = var.install_ingress_nginx ? 1 : 0

  name             = "ingress-nginx"
  namespace        = local.ingress_namespace
  create_namespace = true
  repository       = "https://kubernetes.github.io/ingress-nginx"
  chart            = "ingress-nginx"
  version          = var.ingress_nginx_version

  values = [yamlencode({
    controller = {
      service = {
        # A regional external passthrough load balancer. `Local` keeps the
        # client's source address, which matters for rate limiting and for
        # anything reading X-Forwarded-For.
        externalTrafficPolicy = "Local"
      }
      replicaCount = 2
    }
  })]

  timeout = 600
  wait    = true
}

# -- TLS ----------------------------------------------------------------------

resource "helm_release" "cert_manager" {
  count = var.install_cert_manager ? 1 : 0

  name             = "cert-manager"
  namespace        = "cert-manager"
  create_namespace = true
  repository       = "https://charts.jetstack.io"
  chart            = "cert-manager"
  version          = var.cert_manager_version

  values = [yamlencode({
    crds = { enabled = true }
  })]

  timeout = 600
  wait    = true
}

# -- DNS ----------------------------------------------------------------------

resource "google_service_account" "external_dns" {
  count = var.install_external_dns ? 1 : 0

  account_id   = "${var.name}-external-dns"
  display_name = "Tamtree external-dns"
}

resource "google_project_iam_member" "external_dns" {
  count = var.install_external_dns ? 1 : 0

  project = var.project_id
  role    = "roles/dns.admin"
  member  = "serviceAccount:${google_service_account.external_dns[0].email}"
}

resource "google_service_account_iam_member" "external_dns_workload_identity" {
  count = var.install_external_dns ? 1 : 0

  service_account_id = google_service_account.external_dns[0].name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[external-dns/external-dns]"
}

resource "helm_release" "external_dns" {
  count = var.install_external_dns ? 1 : 0

  name             = "external-dns"
  namespace        = "external-dns"
  create_namespace = true
  repository       = "https://kubernetes-sigs.github.io/external-dns"
  chart            = "external-dns"
  version          = var.external_dns_version

  values = [yamlencode({
    provider = { name = "google" }
    extraArgs = [
      "--google-project=${var.project_id}",
    ]
    serviceAccount = {
      annotations = {
        "iam.gke.io/gcp-service-account" = google_service_account.external_dns[0].email
      }
    }
    # Without a txtOwnerId, two clusters sharing a zone each delete the other's
    # records.
    txtOwnerId    = var.name
    domainFilters = [var.domain]
    policy        = "sync"
  })]

  timeout = 600
  wait    = true
}

# -- Autoscaling --------------------------------------------------------------

resource "helm_release" "keda" {
  count = var.install_keda ? 1 : 0

  name             = "keda"
  namespace        = "keda"
  create_namespace = true
  repository       = "https://kedacore.github.io/charts"
  chart            = "keda"
  version          = var.keda_version

  timeout = 600
  wait    = true
}

# -- The application ----------------------------------------------------------

resource "helm_release" "tamtree" {
  count = var.deploy_app ? 1 : 0

  name      = var.name
  namespace = kubernetes_namespace.app.metadata[0].name

  repository = var.chart_repository
  chart      = "tamtree"
  version    = var.chart_version

  # Layered lowest to highest: the sizing preset, then everything this stack
  # knows, then the operator's own overrides.
  values = compact([
    file("${path.module}/../../../helm/tamtree/values-${var.preset}.yaml"),
    module.chart_values.values,
    var.extra_values,
  ])

  # A first install runs migrations and provision-roles as hooks against a cold
  # database, and pulls a ~230 MB image onto every node.
  timeout = 900
  wait    = true

  depends_on = [
    helm_release.keda,
    helm_release.ingress_nginx,
    module.temporal,
  ]
}
