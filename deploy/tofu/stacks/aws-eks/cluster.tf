# EKS control plane, one managed node group, and the addons a cluster needs
# before anything useful runs on it.
#
# Same reasoning as network.tf for using the module: EKS from raw resources
# means two IAM roles and five policy attachments, the OIDC provider and its
# thumbprint, the cluster security group rules, four addons with their own
# versions, and — since EKS v20 — access entries rather than the old aws-auth
# ConfigMap. The module tracks those API changes; a hand-rolled copy would be
# tracking them from a repo that has no AWS account to notice with.

module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "~> 21.24"

  name               = var.name
  kubernetes_version = var.kubernetes_version

  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnets

  endpoint_public_access       = var.cluster_endpoint_public_access
  endpoint_public_access_cidrs = var.cluster_public_access_cidrs

  # Whoever runs `tofu apply` gets cluster-admin. Without this the cluster is
  # created and then unreachable by its own creator, which is EKS's default and
  # is a genuinely confusing first experience.
  enable_cluster_creator_admin_permissions = true

  addons = {
    coredns    = {}
    kube-proxy = {}
    vpc-cni = {
      # Runs before the node group so pods on the first nodes get addresses.
      before_compute = true
    }
    aws-ebs-csi-driver = {
      # Bundled infra is off in this stack, so nothing here needs a PVC today.
      # It is installed anyway because the first thing an operator adds — a
      # Prometheus with retention, a self-hosted Temporal's own storage — will,
      # and a PVC that stays Pending with no CSI driver is an unpleasant way to
      # find that out.
      service_account_role_arn = module.ebs_csi_irsa.arn
    }
  }

  # `default` plus whatever the caller adds — see var.extra_node_groups.
  eks_managed_node_groups = merge({
    default = {
      ami_type       = var.node_ami_type
      instance_types = var.node_instance_types

      min_size     = var.node_min_size
      max_size     = var.node_max_size
      desired_size = var.node_desired_size

      disk_size = var.node_disk_size

      labels = {
        "tamtree.io/pool" = "default"
      }
    }
  }, var.extra_node_groups)
}

# IRSA for the EBS CSI driver: the controller assumes this role through the
# cluster's OIDC provider instead of holding a static key.
module "ebs_csi_irsa" {
  source  = "terraform-aws-modules/iam/aws//modules/iam-role-for-service-accounts"
  version = "~> 6.6"

  name                  = "${var.name}-ebs-csi"
  attach_ebs_csi_policy = true

  oidc_providers = {
    main = {
      provider_arn               = module.eks.oidc_provider_arn
      namespace_service_accounts = ["kube-system:ebs-csi-controller-sa"]
    }
  }
}
