# Reference architecture — not a supported product. Validate-only; never applied by CI.

terraform {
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

  # NO `backend` BLOCK, and its absence is load-bearing rather than an omission.
  #
  # CI runs `tofu init -backend=false`, `validate` and `tflint` here and holds no
  # cloud credentials. With no backend configured there is no state for CI to
  # read or write and nothing for an `apply` to act on, so the accept criterion
  # — "no CI path can ever apply it" — holds structurally rather than by
  # convention. Adding a backend here would weaken that; configure one in a
  # `-backend-config` at init time if you ever genuinely apply this.
}

# The cluster this stack extends is created by module.base, so these providers
# are configured from its outputs. Same first-apply chicken-and-egg as the base
# stack, one level deeper — see README.md.
provider "kubernetes" {
  host                   = module.base.cluster_endpoint
  cluster_ca_certificate = base64decode(module.base.cluster_certificate_authority_data)

  exec {
    api_version = "client.authentication.k8s.io/v1beta1"
    command     = "aws"
    args        = ["eks", "get-token", "--cluster-name", module.base.cluster_name, "--region", var.region]
  }
}
