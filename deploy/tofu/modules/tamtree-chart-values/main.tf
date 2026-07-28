# The values every managed-Kubernetes stack hands the Tamtree chart.
#
# One module rather than a copy per stack, for a reason that is not tidiness:
# this is the contract between the infrastructure and the application, and a
# contract with two copies has two versions of the truth the first time the
# chart changes a key. EKS and GKE differ in how they bind a pod to a cloud
# identity and in nothing else that reaches these values.
#
# It creates nothing and needs no provider, which is what lets
# `scripts/check_tofu_chart_values.py` evaluate it with dummy inputs and run
# `helm template` over the result — a real test of the contract, on a machine
# with no cloud account. Keep resources out of here or that test stops working.

terraform {
  required_version = ">= 1.5"
}

locals {
  values = yamlencode({
    image = merge(
      { repository = var.image_repository },
      var.image_tag != "" ? { tag = var.image_tag } : {},
    )

    # Every backing service is real and external. That is the whole point of
    # this tier: the chart's bundled Postgres/Redis/MinIO are single-replica
    # demo artefacts, and a single-replica in-cluster database is one node
    # failure from an outage and one `helm uninstall` from data loss.
    postgresql = { enabled = false }
    redis      = { enabled = false }
    minio      = { enabled = false }

    # ...except Temporal, when the operator has explicitly asked for the demo
    # mode. Otherwise the app points at a real cluster.
    temporal = { enabled = var.temporal_bundled }

    config = {
      env = "prod"
      # A5/§18.1: the Helm shape is always multi-node, so file:// is refused at
      # boot and an s3:// object store is mandatory.
      multiNode = true
      publicUrl = "https://${var.domain}"

      temporal = {
        address = var.temporal_address
      }

      objectStore = {
        bucket      = var.bucket
        region      = var.region
        endpointUrl = var.object_store_endpoint
      }
    }

    externalDatabase = {
      url        = var.db_url_owner
      runtimeUrl = var.db_url_app
      engineUrl  = var.db_url_engine
      threadsUrl = var.db_url_threads
    }

    externalRedis = {
      url = var.redis_url
    }

    # The S3 credential keys are present only when there is one, so the chart
    # can leave them out of its Secret entirely and boto3's default chain can
    # reach the pod's cloud identity. On EKS that is IRSA and these stay empty;
    # on GKE the S3-compatible GCS endpoint needs HMAC keys and they do not.
    secrets = merge(
      {
        rootKey   = var.root_key
        jwtSecret = var.jwt_secret
      },
      var.object_store_access_key != "" ? { awsAccessKeyId = var.object_store_access_key } : {},
      var.object_store_secret_key != "" ? { awsSecretAccessKey = var.object_store_secret_key } : {},
    )

    serviceAccount = {
      create      = true
      name        = var.service_account_name
      annotations = var.service_account_annotations
    }

    ingress = {
      enabled     = var.ingress_enabled
      className   = var.ingress_class
      host        = var.domain
      annotations = var.ingress_annotations
      tls = {
        enabled    = true
        secretName = var.tls_secret
      }
    }

    keda = { enabled = var.keda_enabled }

    networkPolicy = {
      enabled                    = true
      ingressControllerNamespace = var.ingress_namespace
    }
  })
}
