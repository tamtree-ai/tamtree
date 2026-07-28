terraform {
  required_version = ">= 1.5"

  required_providers {
    hcloud = {
      source  = "hetznercloud/hcloud"
      version = "~> 1.48"
    }
  }
}

provider "hcloud" {
  # Empty by default so HCLOUD_TOKEN in the environment wins. A token belongs in
  # your shell or a secret manager, not in a tfvars file that ends up in a
  # backup.
  token = var.hcloud_token != "" ? var.hcloud_token : null
}
