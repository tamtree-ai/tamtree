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

  db_host = aws_db_instance.this.address
  db_port = aws_db_instance.this.port

  # SEC-C1: the owner runs migrations; api/webhook, workers and the thread
  # store each connect as their own non-owner NOBYPASSRLS login so Row-Level
  # Security enforces tenant isolation. The chart's provision-roles Job mints
  # the three logins from these URLs.
  #
  # sslmode=require on every one of them: RDS is configured to refuse anything
  # else, and asyncpg does not negotiate TLS by default.
  db_url = { for role, password in {
    (var.db_username) = random_password.db_owner.result
    tamtree_app       = random_password.db_app.result
    tamtree_engine    = random_password.db_engine.result
    tamtree_threads   = random_password.db_threads.result
    } : role => "postgresql+asyncpg://${role}:${password}@${local.db_host}:${local.db_port}/${var.db_name}?ssl=require"
  }

  redis_url = "redis://${aws_elasticache_cluster.this.cache_nodes[0].address}:${aws_elasticache_cluster.this.cache_nodes[0].port}/0"

  ingress_namespace = "ingress-nginx"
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
        annotations = {
          # NLB rather than the legacy Classic Load Balancer, and IP targets
          # rather than instance targets so traffic reaches pods without a
          # second hop through kube-proxy.
          "service.beta.kubernetes.io/aws-load-balancer-type"            = "external"
          "service.beta.kubernetes.io/aws-load-balancer-nlb-target-type" = "ip"
          "service.beta.kubernetes.io/aws-load-balancer-scheme"          = "internet-facing"
        }
      }
      # Two replicas so a node drain is not an outage for every request.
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

# The ClusterIssuer is NOT created here, and that is a considered omission
# rather than an oversight.
#
# It is an instance of a CRD that cert-manager installs, so the obvious tool —
# `kubernetes_manifest` — is the wrong one: that resource reads the API server's
# schema at PLAN time, which means it fails against a cluster that does not
# exist yet and fails again against one whose CRDs are installed later in the
# same apply. It would turn every first apply of this stack into an error, and
# the error would be about a type lookup rather than about anything the operator
# did.
#
# So the manifest is emitted as an output instead and applied once, by hand,
# after cert-manager is up. `tofu output -raw cluster_issuer_manifest`. One
# `kubectl apply` beats a resource that cannot plan.
locals {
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

# -- DNS ----------------------------------------------------------------------

# The IAM module ships an external-dns policy scoped to named hosted zones, so
# there is no hand-written policy document here. Fewer lines is the smaller
# benefit; the larger one is that the scoping is upstream's problem to keep
# correct as the Route 53 API changes.
module "external_dns_irsa" {
  count = var.install_external_dns ? 1 : 0

  source  = "terraform-aws-modules/iam/aws//modules/iam-role-for-service-accounts"
  version = "~> 6.6"

  name = "${var.name}-external-dns"

  attach_external_dns_policy    = true
  external_dns_hosted_zone_arns = ["arn:aws:route53:::hostedzone/${var.route53_zone_id}"]

  oidc_providers = {
    main = {
      provider_arn               = module.eks.oidc_provider_arn
      namespace_service_accounts = ["external-dns:external-dns"]
    }
  }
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
    provider = { name = "aws" }
    env = [{
      name  = "AWS_DEFAULT_REGION"
      value = var.region
    }]
    serviceAccount = {
      annotations = {
        "eks.amazonaws.com/role-arn" = module.external_dns_irsa[0].arn
      }
    }
    # Only touch records this cluster owns. Without a txtOwnerId, two clusters
    # sharing a zone will each delete the other's records.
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
