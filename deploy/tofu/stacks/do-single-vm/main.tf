# One DigitalOcean droplet running the production Compose shape, with two
# toggles the Hetzner stack does not have: managed Postgres and Spaces as the
# backup target.
#
# DNS is not managed here — `tofu output dns_records` prints what to create.
# DigitalOcean can host your zone, but most operators' zones live elsewhere and
# an unused resource is a maintenance cost with no reader.

locals {
  # The droplet reaches a managed cluster over the VPC when both sit in the same
  # region, which keeps that traffic off the public internet and off the bill.
  pg_host = var.use_managed_pg ? digitalocean_database_cluster.pg[0].private_host : ""
  pg_port = var.use_managed_pg ? digitalocean_database_cluster.pg[0].port : 5432
  pg_user = var.use_managed_pg ? digitalocean_database_cluster.pg[0].user : ""
  pg_pass = var.use_managed_pg ? digitalocean_database_cluster.pg[0].password : ""

  # Spaces is S3-compatible, so restic addresses it exactly as it would S3.
  spaces_repo = var.use_spaces_backup ? "s3:${var.region}.digitaloceanspaces.com/${digitalocean_spaces_bucket.backups[0].name}/tamtree" : var.restic_repository

  restic_env = var.use_spaces_backup ? {
    AWS_ACCESS_KEY_ID     = var.spaces_access_key
    AWS_SECRET_ACCESS_KEY = var.spaces_secret_key
  } : var.restic_env
}

module "boot" {
  source = "../../modules/cloud-init-compose"

  domain              = var.domain
  acme_email          = var.acme_email
  tamtree_repo_url    = var.tamtree_repo_url
  tamtree_ref         = var.tamtree_ref
  tamtree_image       = var.tamtree_image
  operator_user       = var.operator_user
  ssh_authorized_keys = var.ssh_authorized_keys
  ssh_allowed_cidr    = var.ssh_allowed_cidr
  timezone            = var.timezone
  memory_limit        = var.memory_limit

  enable_minio      = var.enable_minio
  enable_backup     = var.enable_backup
  restic_repository = local.spaces_repo
  restic_env        = local.restic_env
  backup_schedule   = var.backup_schedule

  # Empty host keeps the bundled Postgres; a value moves the app AND Temporal
  # onto the managed cluster and drops the bundled one out of the graph.
  external_database_host     = local.pg_host
  external_database_port     = local.pg_port
  external_database_user     = local.pg_user
  external_database_password = local.pg_pass
  external_database_name     = var.managed_pg_database
  external_database_sslmode  = "require"
}

resource "digitalocean_ssh_key" "operator" {
  for_each = { for idx, key in var.ssh_authorized_keys : idx => key }

  name       = "${var.name}-${each.key}"
  public_key = each.value
}

resource "digitalocean_droplet" "this" {
  name       = var.name
  image      = var.os_image
  size       = var.droplet_size
  region     = var.region
  vpc_uuid   = var.vpc_uuid
  ssh_keys   = [for k in digitalocean_ssh_key.operator : k.fingerprint]
  user_data  = module.boot.cloud_init
  monitoring = true
  ipv6       = true
  tags       = concat(["tamtree"], var.tags)

  # `user_data` is replace-forcing, which is what you want: cloud-init runs
  # once, so changing a first-boot input means a new server, not an edited one.
}

resource "digitalocean_reserved_ip" "this" {
  droplet_id = digitalocean_droplet.this.id
  region     = var.region
}

resource "digitalocean_firewall" "this" {
  name        = "${var.name}-fw"
  droplet_ids = [digitalocean_droplet.this.id]

  inbound_rule {
    protocol         = "tcp"
    port_range       = "22"
    source_addresses = [var.ssh_allowed_cidr]
  }

  inbound_rule {
    protocol         = "tcp"
    port_range       = "80"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }

  inbound_rule {
    protocol         = "tcp"
    port_range       = "443"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }

  inbound_rule {
    protocol         = "icmp"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }

  # Egress must be opened explicitly on DigitalOcean, unlike Hetzner. A firewall
  # with no outbound rule leaves the droplet unable to reach package mirrors,
  # the container registry or any model provider — and first boot then hangs
  # while looking perfectly healthy from the console.
  outbound_rule {
    protocol              = "tcp"
    port_range            = "1-65535"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }

  outbound_rule {
    protocol              = "udp"
    port_range            = "1-65535"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }

  outbound_rule {
    protocol              = "icmp"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }
}

# -- Optional managed Postgres ------------------------------------------------

resource "digitalocean_database_cluster" "pg" {
  count = var.use_managed_pg ? 1 : 0

  name       = "${var.name}-pg"
  engine     = "pg"
  version    = var.managed_pg_version
  size       = var.managed_pg_size
  region     = var.region
  node_count = 1

  # Losing the server is not the same event as losing the database.
  lifecycle {
    prevent_destroy = true
  }
}

resource "digitalocean_database_db" "app" {
  count = var.use_managed_pg ? 1 : 0

  cluster_id = digitalocean_database_cluster.pg[0].id
  name       = var.managed_pg_database
}

# Temporal keeps its own two databases. On this tier they share the cluster:
# a second cluster doubles the bill for a workload that does not need it.
resource "digitalocean_database_db" "temporal" {
  count = var.use_managed_pg ? 1 : 0

  cluster_id = digitalocean_database_cluster.pg[0].id
  name       = "temporal"
}

resource "digitalocean_database_db" "temporal_visibility" {
  count = var.use_managed_pg ? 1 : 0

  cluster_id = digitalocean_database_cluster.pg[0].id
  name       = "temporal_visibility"
}

# Only the droplet may reach the cluster. Without this it is open to the
# internet with a password in front of it, which is not the posture you want on
# the thing holding every workspace's data.
resource "digitalocean_database_firewall" "pg" {
  count = var.use_managed_pg ? 1 : 0

  cluster_id = digitalocean_database_cluster.pg[0].id

  rule {
    type  = "droplet"
    value = digitalocean_droplet.this.id
  }
}

# -- Optional Spaces bucket as the restic target ------------------------------

resource "digitalocean_spaces_bucket" "backups" {
  count = var.use_spaces_backup ? 1 : 0

  name   = var.spaces_bucket_name
  region = var.region
  acl    = "private"

  versioning {
    enabled = true
  }

  lifecycle {
    prevent_destroy = true
  }
}
