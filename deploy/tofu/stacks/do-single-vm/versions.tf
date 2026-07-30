terraform {
  required_version = ">= 1.5"

  required_providers {
    digitalocean = {
      source  = "digitalocean/digitalocean"
      version = "~> 2.43"
    }
  }
}

provider "digitalocean" {
  # Empty by default so DIGITALOCEAN_TOKEN in the environment wins.
  token = var.do_token != "" ? var.do_token : null

  # Spaces uses S3-style credentials rather than the API token. Only needed when
  # use_spaces_backup is on; harmless when empty.
  spaces_access_id  = var.spaces_access_key != "" ? var.spaces_access_key : null
  spaces_secret_key = var.spaces_secret_key != "" ? var.spaces_secret_key : null
}
