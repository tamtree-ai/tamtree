variable "do_token" {
  description = "DigitalOcean API token. Prefer DIGITALOCEAN_TOKEN in the environment — a token in a file is a token in a backup."
  type        = string
  sensitive   = true
  default     = ""
}

variable "name" {
  description = "Name prefix for every resource in this stack."
  type        = string
  default     = "tamtree"
}

variable "region" {
  description = "DigitalOcean region slug (nyc3, fra1, lon1, sgp1…). The managed database and Spaces bucket use it too, so a mismatch means public-internet traffic and a bigger bill."
  type        = string
  default     = "fra1"
}

variable "droplet_size" {
  description = "Droplet slug. The default is the `team` band from https://docs.tamtree.io/self-hosting/size-and-cost/sizing/ (4 vCPU / 8 GB). `s-2vcpu-4gb` is the hobby band and tight — the app idles at ~1.1 GiB before serving anything."
  type        = string
  default     = "s-4vcpu-8gb"
}

variable "os_image" {
  description = "Base image. The cloud-init assumes Ubuntu (apt, the Docker apt repository, ufw)."
  type        = string
  default     = "ubuntu-24-04-x64"
}

variable "vpc_uuid" {
  description = "VPC to place the droplet in. Empty uses the region default, which is what the managed database's private host expects."
  type        = string
  default     = null
}

variable "tags" {
  description = "Extra droplet tags."
  type        = list(string)
  default     = []
}

# -- Managed Postgres ---------------------------------------------------------

variable "use_managed_pg" {
  description = "Run Postgres as a managed cluster instead of a container. Moves Temporal's two databases there as well — they cannot be split across instances on this tier. Costs more and removes the database from the list of things you back up by hand."
  type        = bool
  default     = false
}

variable "managed_pg_version" {
  description = "Postgres major version for the managed cluster. pgvector is available on DigitalOcean's Postgres and the app needs it."
  type        = string
  default     = "16"
}

variable "managed_pg_size" {
  description = "Managed cluster size slug. db-s-1vcpu-1gb is the entry tier and is enough for the hobby band."
  type        = string
  default     = "db-s-1vcpu-2gb"
}

variable "managed_pg_database" {
  description = "Application database name on the managed cluster."
  type        = string
  default     = "tamtree"
}

# -- Spaces backup ------------------------------------------------------------

variable "use_spaces_backup" {
  description = "Create a Spaces bucket and point restic at it. Overrides restic_repository."
  type        = bool
  default     = false
}

variable "spaces_bucket_name" {
  description = "Spaces bucket name. Must be globally unique."
  type        = string
  default     = ""
}

variable "spaces_access_key" {
  description = "Spaces access key. These are separate from the API token and are created under API → Spaces Keys."
  type        = string
  default     = ""
  sensitive   = true
}

variable "spaces_secret_key" {
  description = "Spaces secret key."
  type        = string
  default     = ""
  sensitive   = true
}

# -- Passed through to the cloud-init module ----------------------------------

variable "domain" {
  description = "Public hostname. Point it at the reserved IP before first boot, or ACME fails and Caddy retries with backoff."
  type        = string
}

variable "acme_email" {
  description = "Let's Encrypt contact address."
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
  description = "Published image to run. Empty builds on the box."
  type        = string
  default     = ""
}

variable "operator_user" {
  description = "Non-root operator account."
  type        = string
  default     = "tamtree"
}

variable "ssh_authorized_keys" {
  description = "Public keys for the operator account."
  type        = list(string)
  default     = []
}

variable "ssh_allowed_cidr" {
  description = "Source range allowed to reach port 22, in both the cloud firewall and ufw."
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
  description = "Bundled MinIO as the object store. Unnecessary on a single VM."
  type        = bool
  default     = false
}

variable "enable_backup" {
  description = "Run the backup sidecar."
  type        = bool
  default     = true
}

variable "restic_repository" {
  description = "restic target, when not using Spaces."
  type        = string
  default     = ""
}

variable "restic_env" {
  description = "Extra restic environment, when not using Spaces."
  type        = map(string)
  default     = {}
  sensitive   = true
}

variable "backup_schedule" {
  description = "supercronic schedule for the backup sidecar."
  type        = string
  default     = "0 3 * * *"
}
