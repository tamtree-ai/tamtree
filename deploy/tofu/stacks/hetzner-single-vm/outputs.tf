output "ipv4" {
  description = "Public IPv4 address."
  value       = hcloud_server.this.ipv4_address
}

output "ipv6" {
  description = "Public IPv6 address."
  value       = hcloud_server.this.ipv6_address
}

output "dns_records" {
  description = "Records to create in whatever DNS you use. This stack does not manage DNS — see the note at the top of main.tf."
  value = {
    a    = { name = var.domain, type = "A", value = hcloud_server.this.ipv4_address }
    aaaa = { name = var.domain, type = "AAAA", value = hcloud_server.this.ipv6_address }
  }
}

output "ssh" {
  description = "Shell on the box."
  value       = "ssh ${var.operator_user}@${hcloud_server.this.ipv4_address}"
}

output "url" {
  description = "Where the studio answers once first boot finishes."
  value       = "https://${var.domain}"
}

output "restic_password" {
  description = "Encrypts the restic repository. Save it somewhere that is not this state file — without it the backups cannot be read."
  value       = module.boot.restic_password
  sensitive   = true
}

output "next_steps" {
  description = "What to do now, in order."
  value       = <<-EOT
    1. Point DNS at the server, if you have not already:
         ${var.domain}  A     ${hcloud_server.this.ipv4_address}
         ${var.domain}  AAAA  ${hcloud_server.this.ipv6_address}

    2. First boot takes roughly 5-10 minutes: package updates, the Docker
       install, the image pull, then the migrate and provision-roles jobs.
       Watch it finish:
         ssh ${var.operator_user}@${hcloud_server.this.ipv4_address} 'cloud-init status --wait'
       If it fails, the log is /var/log/cloud-init-output.log and the boot
       script is re-runnable: sudo bash /opt/tamtree/first-boot.sh

    3. Open https://${var.domain} and register the first workspace. Then set
       config allowWorkspaceCreate=false so the internet cannot mint more.

    4. Save the restic password somewhere other than state:
         tofu output -raw restic_password
       ${var.enable_backup && var.restic_repository != "" ? "Backups run ${var.backup_schedule}. Rehearse a restore before you need one: https://docs.tamtree.io/self-hosting/keep-it-running/backup-restore/" : "NOTE: no restic_repository set, so NOTHING IS BEING BACKED UP."}
  EOT
}
