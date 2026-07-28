terraform {
  # 1.5, not 1.6+: this is the last Terraform version under MPL-2.0, and
  # pinning the floor here keeps the stacks runnable by operators on either
  # tool. OpenTofu is what we test with (see deploy/tofu/README.md).
  required_version = ">= 1.5"

  required_providers {
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}
