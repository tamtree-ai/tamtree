variable "hcloud_token" {
  description = "Hetzner Cloud API token with read+write. Supply it via HCLOUD_TOKEN in the environment rather than a tfvars file — a token in a file is a token in a backup."
  type        = string
  sensitive   = true
  default     = ""
}

variable "name" {
  description = "Name prefix for every resource in this stack."
  type        = string
  default     = "tamtree"
}

variable "location" {
  description = "Hetzner location. nbg1/fsn1/hel1 are EU, ash/hil are US. Pick one near your users — this is the single biggest latency lever you have."
  type        = string
  default     = "nbg1"
}

variable "server_type" {
  description = "Hetzner server type. The default is the `team` band from https://docs.tamtree.io/self-hosting/size-and-cost/sizing/ (4 vCPU / 8 GB): CPX31. CPX21 (3 vCPU / 4 GB) fits the hobby band and is tight — the app alone idles at ~1.1 GiB."
  type        = string
  default     = "cpx31"
}

variable "os_image" {
  description = "Base image. The cloud-init assumes Ubuntu (apt, the Docker apt repository, ufw)."
  type        = string
  default     = "ubuntu-24.04"
}

variable "data_volume_size_gb" {
  description = "Separate volume for /var/lib/docker — images, named volumes, the database. 0 keeps everything on the root disk. Size it from the growth formula in https://docs.tamtree.io/self-hosting/size-and-cost/sizing/ (~13.7 MB per 1 000 runs, Temporal being the largest grower). Hetzner volumes start at 10 GB."
  type        = number
  default     = 40

  validation {
    condition     = var.data_volume_size_gb == 0 || var.data_volume_size_gb >= 10
    error_message = "Hetzner volumes are 10 GB minimum. Use 0 to keep data on the root disk."
  }
}

variable "labels" {
  description = "Extra labels applied to the server."
  type        = map(string)
  default     = {}
}

# -- Passed through to the cloud-init module ----------------------------------

variable "domain" {
  description = "Public hostname. Point it at the server's IP before first boot, or ACME fails and Caddy retries with backoff — see the README's ordering note."
  type        = string
}

variable "acme_email" {
  description = "Let's Encrypt contact address for expiry warnings."
  type        = string
}

variable "tamtree_ref" {
  description = "Git tag or SHA to deploy."
  type        = string
}

variable "tamtree_repo_url" {
  description = "Git remote to clone the deployment files from."
  type        = string
  default     = "https://github.com/tamtree-ai/tamtree.git"
}

variable "tamtree_image" {
  description = "Published image to run. Empty builds on the box, which a 4 GB server will struggle with."
  type        = string
  default     = ""
}

variable "operator_user" {
  description = "Non-root operator account."
  type        = string
  default     = "tamtree"
}

variable "ssh_authorized_keys" {
  description = "Public keys for the operator account. Hetzner also registers them on the server."
  type        = list(string)
  default     = []
}

variable "ssh_allowed_cidr" {
  description = "Source range allowed to reach port 22, in both the Hetzner firewall and ufw."
  type        = string
  default     = "0.0.0.0/0"
}

variable "timezone" {
  description = "System timezone."
  type        = string
  default     = "UTC"
}

variable "memory_limit" {
  description = "mem_limit for the application container."
  type        = string
  default     = "2560m"
}

variable "enable_minio" {
  description = "Bundled MinIO as the object store. Unnecessary on a single VM, where file:// works."
  type        = bool
  default     = false
}

variable "enable_backup" {
  description = "Run the backup sidecar. Needs restic_repository."
  type        = bool
  default     = true
}

variable "restic_repository" {
  description = "restic target, off this machine. Hetzner Storage Box over SFTP is the obvious pairing here."
  type        = string
  default     = ""
}

variable "restic_env" {
  description = "Extra restic environment (S3 credentials, for example)."
  type        = map(string)
  default     = {}
  sensitive   = true
}

variable "backup_schedule" {
  description = "supercronic schedule for the backup sidecar."
  type        = string
  default     = "0 3 * * *"
}
