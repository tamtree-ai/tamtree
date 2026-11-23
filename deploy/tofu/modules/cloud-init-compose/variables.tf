variable "domain" {
  description = "Public hostname Caddy issues a certificate for. Must already resolve to this server before first boot, or ACME fails and Caddy retries with backoff."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9.-]+\\.[a-z]{2,}$", var.domain))
    error_message = "domain must be a fully-qualified hostname, e.g. tamtree.example.com."
  }
}

variable "acme_email" {
  description = "Contact address for Let's Encrypt expiry notices."
  type        = string
}

variable "tamtree_repo_url" {
  description = "Git remote the server clones the deployment files from."
  type        = string
  default     = "https://github.com/tamtree-ai/tamtree.git"
}

variable "tamtree_ref" {
  description = "Git tag or SHA to deploy. A branch name works but defeats the point: the server re-clones on rebuild and you want that reproducible."
  type        = string

  validation {
    condition     = var.tamtree_ref != "main"
    error_message = "Pin a tag or SHA, not `main` — a rebuilt server must land on the same version it had."
  }
}

variable "tamtree_image" {
  description = "Image reference to run. Empty builds from the cloned source on the box, which needs ~4 GB of RAM free and several minutes; a published tag is the sane default for a small VM."
  type        = string
  default     = ""
}

variable "operator_user" {
  description = "Non-root user created for day-to-day operation. Added to the docker group, which is root-equivalent — see the module README."
  type        = string
  default     = "tamtree"
}

variable "ssh_authorized_keys" {
  description = "Public keys authorised for the operator user. Empty means no SSH access at all except whatever the provider injects for root."
  type        = list(string)
  default     = []
}

variable "ssh_allowed_cidr" {
  description = "Source range ufw accepts SSH from. The default is open, which is fine for a key-only host and worth narrowing if you have a static address."
  type        = string
  default     = "0.0.0.0/0"
}

variable "data_device" {
  description = "Block device to hold /var/lib/docker (images, volumes, the database). Empty keeps everything on the root disk, which is fine until it is not — a full root disk takes the whole server down, and Postgres plus images fill one faster than operators expect. Formatted ext4 only if it has no filesystem, so re-applying never eats data."
  type        = string
  default     = ""
}

variable "timezone" {
  description = "System timezone. Affects log timestamps and the backup sidecar's schedule."
  type        = string
  default     = "UTC"
}

variable "enable_minio" {
  description = "Run the bundled MinIO as the object store (`--profile minio`). Off means the single-node `file://` store, which is correct for one VM and cannot be shared with a second."
  type        = bool
  default     = false
}

variable "enable_backup" {
  description = "Run the backup sidecar (`--profile backup`). Requires restic_repository."
  type        = bool
  default     = true
}

variable "restic_repository" {
  description = "restic target — S3, B2, SFTP, anything restic speaks. **Point it off this machine.** A backup on the disk you are backing up survives exactly the failures that do not matter."
  type        = string
  default     = ""

  validation {
    condition     = var.restic_repository == "" || !startswith(var.restic_repository, "/")
    error_message = "restic_repository is a local path. That is not a backup — it dies with the volume it sits on. Use s3:, b2:, sftp: or similar."
  }
}

variable "restic_env" {
  description = "Extra environment for restic (e.g. AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY for an S3 target). Written to a 0600 file, never to the compose file."
  type        = map(string)
  default     = {}
  sensitive   = true
}

variable "backup_schedule" {
  description = "supercronic schedule for the backup sidecar."
  type        = string
  default     = "0 3 * * *"
}

variable "memory_limit" {
  description = "mem_limit for the application container. The default matches the prod overlay; lower it with postgres together on a 4 GB box (https://docs.tamtree.io/self-hosting/size-and-cost/sizing/)."
  type        = string
  default     = "2560m"
}

# -- Secrets ------------------------------------------------------------------
# Every one of these is generated when left empty, so a working install needs no
# secret material in your tfvars. Supplying them is for operators who already
# manage secrets elsewhere. Either way they end up in STATE — see the README.

variable "root_key" {
  description = "TAMTREE_ROOT_KEY (credential encryption). Generated when empty. Rotating it strands existing stored credentials."
  type        = string
  default     = ""
  sensitive   = true
}

variable "jwt_secret" {
  description = "TAMTREE_JWT_SECRET (session signing). Generated when empty. Rotating it logs everyone out."
  type        = string
  default     = ""
  sensitive   = true
}

variable "postgres_password" {
  description = "Owner role password for the bundled Postgres. Generated when empty."
  type        = string
  default     = ""
  sensitive   = true
}

# -- External (managed) Postgres ----------------------------------------------
# Set external_database_host to move off the bundled Postgres. Temporal moves
# with it — it keeps its own two databases on the same instance — so the whole
# group has to be pointed at once, which is why this is a block of variables
# rather than one URL.

variable "external_database_host" {
  description = "Managed Postgres host. Empty runs the bundled Postgres. Requires the pgvector extension to be available on the cluster."
  type        = string
  default     = ""
}

variable "external_database_port" {
  description = "Managed Postgres port."
  type        = number
  default     = 5432
}

variable "external_database_user" {
  description = "Owner/admin role. Needs CREATEROLE, because provision-roles mints the three non-owner runtime logins (SEC-C1)."
  type        = string
  default     = ""
}

variable "external_database_password" {
  description = "Password for that role."
  type        = string
  default     = ""
  sensitive   = true
}

variable "external_database_name" {
  description = "Application database on the managed cluster."
  type        = string
  default     = "tamtree"
}

variable "external_database_sslmode" {
  description = "libpq sslmode for the application connection. Managed providers generally require `require` or stricter."
  type        = string
  default     = "require"
}
