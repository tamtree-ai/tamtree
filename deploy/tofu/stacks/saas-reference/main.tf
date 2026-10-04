# Reference architecture — not a supported product. Validate-only; never applied by CI.
#
# The hosted posture from docs/self-hosting/advanced/saas-reference.md, expressed as the parts of
# it that are infrastructure.
#
# This **extends** stacks/aws-eks rather than copying it: the whole cluster,
# database, cache, bucket and application release come from that stack as a
# module, and everything below is the tenancy delta. If the two ever disagree,
# the base stack wins — that is the point of consuming it rather than forking
# it, and it is the infrastructure counterpart of the "do not fork the chart"
# rule the design document is built around.

module "base" {
  source = "../aws-eks"

  name   = var.name
  domain = var.domain
  region = var.region

  # -- Enterprise data posture (P3) -------------------------------------------
  # Each of these is a base-stack default deliberately overridden upward,
  # because the base stack sizes for one operator and this sizes for tenants who
  # did not choose the trade.
  bucket_versioning        = true
  db_multi_az              = true
  ha_nat                   = true
  db_backup_retention_days = 30

  # -- Tiered node groups -----------------------------------------------------
  # The base stack's `default` group carries the control path. These two are the
  # tenancy delta, both tainted so nothing lands on them by accident.
  extra_node_groups = {
    pooled = {
      ami_type       = var.node_ami_type
      instance_types = var.pooled_instance_types
      min_size       = var.pooled_min_size
      max_size       = var.pooled_max_size
      desired_size   = var.pooled_min_size

      labels = {
        "tamtree.io/pool" = "pooled"
        "tamtree.io/tier" = "pooled"
      }

      taints = {
        tier = {
          key    = "tamtree.io/tier"
          value  = "pooled"
          effect = "NO_SCHEDULE"
        }
      }
    }

    # Dedicated-tier tenants: nodes nobody else shares. That is a
    # noisy-neighbour answer, not a security one — see README.md.
    dedicated = {
      ami_type       = var.node_ami_type
      instance_types = var.dedicated_instance_types
      min_size       = var.dedicated_min_size
      max_size       = var.dedicated_max_size
      desired_size   = var.dedicated_min_size

      labels = {
        "tamtree.io/pool" = "dedicated"
        "tamtree.io/tier" = "dedicated"
      }

      taints = {
        tier = {
          key    = "tamtree.io/tier"
          value  = "dedicated"
          effect = "NO_SCHEDULE"
        }
      }
    }
  }

  # Everything here is a toggle the chart already has. `priorityClassName` was
  # added to the chart in P9.3 for exactly this reason — so this file would not
  # have to fork anything.
  extra_values = local.tenancy_values

  temporal_mode = var.temporal_mode
}

locals {
  # Tolerations matching the taints above. A pod without them lands on the
  # control-path nodes, which is what the taints exist to prevent.
  pooled_scheduling = {
    nodeSelector = { "tamtree.io/tier" = "pooled" }
    tolerations = [{
      key      = "tamtree.io/tier"
      operator = "Equal"
      value    = "pooled"
      effect   = "NoSchedule"
    }]
    priorityClassName = kubernetes_priority_class_v1.pooled.metadata[0].name
  }

  tenancy_values = yamlencode({
    # The control path outranks every tenant workload. Without this, a full
    # cluster evicts whatever is convenient — and if that is the api, every
    # tenant is down rather than one.
    api = {
      priorityClassName = kubernetes_priority_class_v1.system.metadata[0].name
    }
    webhook = {
      priorityClassName = kubernetes_priority_class_v1.system.metadata[0].name
    }

    workers = {
      # Pooled tenants share these two pools.
      default = local.pooled_scheduling
      crew    = local.pooled_scheduling
      # The system pool runs control-path work, not tenant work.
      system = {
        priorityClassName = kubernetes_priority_class_v1.system.metadata[0].name
      }
    }

    # P5.2's default-deny plus the egress this posture needs. The api is
    # deliberately included: H4/H5 run author-supplied HTTP specs in-process, so
    # a policy that only lets workers out breaks connectors with a timeout
    # rather than an error.
    networkPolicy = {
      enabled                    = true
      ingressControllerNamespace = "ingress-nginx"
      monitoringNamespace        = "monitoring"
    }

    config = {
      # Non-negotiable here: this is what stops a tenant's flow reaching the
      # metadata service, the database, or another tenant's pod IP.
      egressBlockPrivate = true
    }

    extraEnv = [
      {
        # The shipped SEC-D3 gate. Process-wide today, which is why the
        # dedicated-tier relaxation in the design document is a destination
        # rather than a description of this stack.
        name  = "TAMTREE_DEPLOYMENT_PROFILE"
        value = "hosted"
      },
      {
        # Workspaces are minted by the control plane, never by self-service
        # signup into the data plane (WM4 / D-WM2).
        name  = "TAMTREE_ALLOW_WORKSPACE_CREATE"
        value = "false"
      },
    ]
  })
}

# -- PriorityClasses ----------------------------------------------------------
#
# Created here rather than by the chart because they are cluster-scoped: they
# describe how *this cluster* arbitrates between tenants, which is a property of
# the deployment and not of the application.

resource "kubernetes_priority_class_v1" "system" {
  metadata {
    name = "${var.name}-system"
  }
  value       = 1000
  description = "Tamtree control path (api, webhook, system workers). Losing these is an outage for every tenant, not one."
}

resource "kubernetes_priority_class_v1" "dedicated" {
  metadata {
    name = "${var.name}-dedicated"
  }
  value       = 500
  description = "Dedicated-tier tenant workers. A tenant paying for its own pool should not be evicted to make room for a pooled one."
}

resource "kubernetes_priority_class_v1" "pooled" {
  metadata {
    name = "${var.name}-pooled"
  }
  value       = 100
  description = "Pooled tenant workers. The elastic layer, and the first thing to lose under contention."
}
