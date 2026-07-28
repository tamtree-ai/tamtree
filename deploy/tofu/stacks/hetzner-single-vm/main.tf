# One Hetzner Cloud server running the production Compose shape behind Caddy,
# with a separate volume for data and a firewall in front.
#
# DNS is deliberately NOT managed here. Hetzner DNS is a separate provider and
# most operators' zones live somewhere else entirely, so the stack outputs the
# records to create rather than adding a provider dependency for a two-line job.
# `tofu output dns_records` prints them.

locals {
  # Hetzner attaches volumes at a stable by-id path derived from the volume's
  # numeric ID, which is how cloud-init finds the disk without guessing at
  # /dev/sdb and racing the kernel.
  data_device = var.data_volume_size_gb > 0 ? "/dev/disk/by-id/scsi-0HC_Volume_${hcloud_volume.data[0].id}" : ""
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
  data_device         = local.data_device
  memory_limit        = var.memory_limit

  enable_minio      = var.enable_minio
  enable_backup     = var.enable_backup
  restic_repository = var.restic_repository
  restic_env        = var.restic_env
  backup_schedule   = var.backup_schedule
}

resource "hcloud_ssh_key" "operator" {
  for_each = { for idx, key in var.ssh_authorized_keys : idx => key }

  name       = "${var.name}-${each.key}"
  public_key = each.value
}

resource "hcloud_volume" "data" {
  count = var.data_volume_size_gb > 0 ? 1 : 0

  name     = "${var.name}-data"
  size     = var.data_volume_size_gb
  location = var.location
  format   = "ext4"

  # The volume outlives the server on purpose: rebuilding the box should not be
  # the same action as destroying the database. Remove this to allow `destroy`
  # to take the data with it.
  lifecycle {
    prevent_destroy = true
  }
}

resource "hcloud_server" "this" {
  name        = var.name
  server_type = var.server_type
  image       = var.os_image
  location    = var.location

  ssh_keys     = [for k in hcloud_ssh_key.operator : k.id]
  user_data    = module.boot.cloud_init
  firewall_ids = [hcloud_firewall.this.id]

  public_net {
    ipv4_enabled = true
    ipv6_enabled = true
  }

  labels = merge(var.labels, {
    managed_by = "opentofu"
    stack      = "tamtree-hetzner-single-vm"
  })

  # No `replace_triggered_by` here. `user_data` is already replace-forcing in
  # the hcloud provider, which is the behaviour you want: cloud-init runs once,
  # so an in-place update would leave state describing a server that does not
  # exist. It is also why the data volume above refuses to be destroyed — a
  # rebuild must not be the same action as losing the database.
  #
  # Practical consequence: **changing a secret or any first-boot input destroys
  # and recreates the server.** Plan before you apply, every time.
}

resource "hcloud_volume_attachment" "data" {
  count = var.data_volume_size_gb > 0 ? 1 : 0

  volume_id = hcloud_volume.data[0].id
  server_id = hcloud_server.this.id
  automount = false # cloud-init mounts it, before Docker installs
}

resource "hcloud_firewall" "this" {
  name = "${var.name}-fw"

  # ufw on the box enforces the same rules (P2's checklist). Two layers, because
  # a firewall rule that only exists inside the machine is gone the moment the
  # machine is misconfigured.
  rule {
    direction  = "in"
    protocol   = "tcp"
    port       = "22"
    source_ips = [var.ssh_allowed_cidr]
  }

  rule {
    direction  = "in"
    protocol   = "tcp"
    port       = "80"
    source_ips = ["0.0.0.0/0", "::/0"]
  }

  rule {
    direction  = "in"
    protocol   = "tcp"
    port       = "443"
    source_ips = ["0.0.0.0/0", "::/0"]
  }

  # ICMP: ping is how you find out a server is alive before you know why it is
  # not answering on 443.
  rule {
    direction  = "in"
    protocol   = "icmp"
    source_ips = ["0.0.0.0/0", "::/0"]
  }
}
