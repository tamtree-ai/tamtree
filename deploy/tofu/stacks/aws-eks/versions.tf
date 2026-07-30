terraform {
  # 1.5 for the same reason as the single-VM stacks: the last Terraform release
  # under MPL-2.0. OpenTofu is what this is tested with — deploy/tofu/README.md.
  required_version = ">= 1.5"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 3.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.35"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

provider "aws" {
  region = var.region

  default_tags {
    tags = merge({
      "tamtree.io/stack" = var.name
      "ManagedBy"        = "opentofu"
    }, var.tags)
  }
}

# Both Kubernetes-facing providers authenticate with a short-lived token minted
# by the AWS CLI at apply time, rather than the cluster's static certificate.
# `exec` runs on every operation, so a plan an hour later still works; a token
# baked into state would not.
#
# ⚠️ This is the well-known chicken-and-egg in a single-stack cluster+apps
# apply: on the very first run these attributes are unknown until the cluster
# exists. If OpenTofu refuses with an unknown-provider-configuration error,
# build the cluster first and then run the whole thing:
#
#   tofu apply -target=module.eks
#   tofu apply
#
# That is a documented two-step, not a workaround for a bug — see README.md.
provider "kubernetes" {
  host                   = module.eks.cluster_endpoint
  cluster_ca_certificate = base64decode(module.eks.cluster_certificate_authority_data)

  exec {
    api_version = "client.authentication.k8s.io/v1beta1"
    command     = "aws"
    args        = ["eks", "get-token", "--cluster-name", module.eks.cluster_name, "--region", var.region]
  }
}

provider "helm" {
  kubernetes = {
    host                   = module.eks.cluster_endpoint
    cluster_ca_certificate = base64decode(module.eks.cluster_certificate_authority_data)

    exec = {
      api_version = "client.authentication.k8s.io/v1beta1"
      command     = "aws"
      args        = ["eks", "get-token", "--cluster-name", module.eks.cluster_name, "--region", var.region]
    }
  }
}
