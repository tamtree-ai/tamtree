# A self-hosted Temporal cluster from the official chart, storing state in a
# Postgres instance the caller already has.
#
# Cloud-agnostic on purpose: it touches only the Kubernetes and Helm providers,
# so the EKS and GKE stacks pass it an RDS endpoint or a Cloud SQL one and get
# the same cluster. Nothing in here knows which cloud it is on.

locals {
  namespace = var.create_namespace ? kubernetes_namespace.this[0].metadata[0].name : var.namespace

  # The chart names services "<release>-<role>". The frontend is what clients
  # connect to; history, matching and the internal worker are not addressed
  # from outside the cluster.
  frontend_service = "${var.release_name}-frontend"

  db_secret_name = "${var.release_name}-db"

  # Shared by both datastores — same instance, same login, different database.
  sql_common = {
    driverName = "postgres12"
    pluginName = "postgres12"
    # createDatabase is Temporal's own CREATE DATABASE, not a schema migration;
    # manageSchema is what runs the versioned migrations, and is always on
    # because Temporal's schema belongs to Temporal.
    createDatabase = var.create_database
    manageSchema   = true

    connectAddr     = "${var.db_host}:${var.db_port}"
    connectProtocol = "tcp"
    user            = var.db_user

    # Helm-specific keys: the chart strips them out and wires SQL_PASSWORD from
    # the Secret instead of rendering the password into the server's config
    # file, which is the difference between a password in a Secret and a
    # password in a ConfigMap.
    existingSecret = local.db_secret_name
    secretKey      = "password"

    maxConns     = 20
    maxIdleConns = 20

    tls = {
      enabled = var.db_tls_enabled
      # Verify the server's certificate against the system trust store. Every
      # managed provider presents a certificate chaining to a public root, so
      # this needs no caFile — and TLS without verification only protects you
      # from an attacker who cannot be bothered.
      enableHostVerification = var.db_tls_enabled
    }
  }

  values = yamlencode({
    server = {
      replicaCount = var.server_replicas
      resources    = var.server_resources

      metrics = {
        # `prometheus.io/*` annotations on the pods and services. This is what a
        # plain Prometheus with kubernetes_sd discovers; the ServiceMonitor
        # below is what the Prometheus Operator wants. They are alternatives,
        # not a pair, and which one you need depends on how P4's monitoring was
        # installed.
        annotations = {
          enabled = var.metrics_enabled
        }
        serviceMonitor = {
          enabled = var.service_monitor_enabled
        }
      }

      config = {
        persistence = {
          defaultStore     = "default"
          visibilityStore  = "visibility"
          numHistoryShards = var.num_history_shards

          datastores = {
            default = {
              sql = merge(local.sql_common, {
                databaseName = var.database_name
              })
            }
            visibility = {
              sql = merge(local.sql_common, {
                databaseName = var.visibility_database_name
              })
            }
          }
        }
      }
    }

    web = {
      enabled = var.web_enabled
    }

    schema = {
      useHelmHooks = var.use_helm_hooks
    }

    # The chart still defaults these to true for compatibility with Temporal
    # 1.29 images, and its own comment says to turn them off at 1.30 and above.
    # Chart 1.6.0 ships appVersion 1.31.2, so the defaults are stale: leaving
    # them on wraps the server in shims it does not need.
    shims = {
      dockerize         = false
      elasticsearchTool = false
    }
  })
}

resource "kubernetes_namespace" "this" {
  count = var.create_namespace ? 1 : 0

  metadata {
    name = var.namespace
    labels = {
      "app.kubernetes.io/managed-by" = "opentofu"
      "tamtree.io/component"         = "temporal"
    }
  }
}

resource "kubernetes_secret" "db" {
  metadata {
    name      = local.db_secret_name
    namespace = local.namespace
  }

  data = {
    password = var.db_password
  }

  type = "Opaque"
}

resource "helm_release" "temporal" {
  name       = var.release_name
  namespace  = local.namespace
  repository = "https://go.temporal.io/helm-charts"
  chart      = "temporal"
  version    = var.chart_version

  values = compact([local.values, var.extra_values])

  # Schema setup against a cold database is slow, and with use_helm_hooks off
  # the server restarts while it runs. Ten minutes is patience, not optimism.
  timeout = 900
  wait    = true

  depends_on = [kubernetes_secret.db]
}
