output "ipv4" {
  description = "Reserved IP — the address to put in DNS. It survives a droplet rebuild; the droplet's own IP does not."
  value       = digitalocean_reserved_ip.this.ip_address
}

output "droplet_ipv4" {
  description = "The droplet's own address. Use the reserved IP for DNS; this one changes on rebuild."
  value       = digitalocean_droplet.this.ipv4_address
}

output "dns_records" {
  description = "Records to create in whatever DNS you use. This stack does not manage DNS."
  value = {
    a = { name = var.domain, type = "A", value = digitalocean_reserved_ip.this.ip_address }
  }
}

output "ssh" {
  description = "Shell on the box."
  value       = "ssh ${var.operator_user}@${digitalocean_reserved_ip.this.ip_address}"
}

output "url" {
  description = "Where the studio answers once first boot finishes."
  value       = "https://${var.domain}"
}

output "managed_pg_host" {
  description = "Private host of the managed cluster, when one was created."
  value       = var.use_managed_pg ? digitalocean_database_cluster.pg[0].private_host : null
}

output "restic_password" {
  description = "Encrypts the restic repository. Save it outside this state file — without it the backups cannot be read."
  value       = module.boot.restic_password
  sensitive   = true
}

output "next_steps" {
  description = "What to do now, in order."
  value       = <<-EOT
    1. Point DNS at the RESERVED IP (not the droplet's own address, which
       changes on rebuild):
         ${var.domain}  A  ${digitalocean_reserved_ip.this.ip_address}

    2. First boot takes roughly 5-10 minutes. Watch it finish:
         ssh ${var.operator_user}@${digitalocean_reserved_ip.this.ip_address} 'cloud-init status --wait'
       On failure: /var/log/cloud-init-output.log, and the boot script is
       re-runnable with `sudo bash /opt/tamtree/first-boot.sh`.

    3. Open https://${var.domain}, register the first workspace, then set
       config allowWorkspaceCreate=false.

    4. Save the restic password somewhere other than state:
         tofu output -raw restic_password

    ${var.use_managed_pg ? "Managed Postgres is ON: the database is DigitalOcean's to keep alive, and its PITR window is your recovery story for it. The backup sidecar still captures the object store, and still takes a pg_dump — belt and braces, per https://docs.tamtree.io/self-hosting/keep-it-running/backup-restore/." : "Managed Postgres is OFF: the database is a container on this droplet, and the backup sidecar is the only thing standing between you and losing it. Rehearse a restore."}
    ${var.enable_backup && (var.use_spaces_backup || var.restic_repository != "") ? "Backups run ${var.backup_schedule}." : "⚠️ NOTHING IS BEING BACKED UP — set use_spaces_backup or restic_repository."}
  EOT
}
