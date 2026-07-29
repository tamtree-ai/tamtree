# Provider-agnostic first boot for the single-VM tier: it renders cloud-init and
# nothing else. No provider resources, no cloud API — so the same module drives
# Hetzner, DigitalOcean, or a VM you made by hand, and the stacks stay thin.

locals {
  # Generated unless supplied. `random_password` keeps its value in state, so a
  # re-apply does not rotate a live installation's secrets out from under it.
  root_key          = var.root_key != "" ? var.root_key : random_password.root_key.result
  jwt_secret        = var.jwt_secret != "" ? var.jwt_secret : random_password.jwt_secret.result
  postgres_password = var.postgres_password != "" ? var.postgres_password : random_password.postgres.result

  # Role passwords are never operator-supplied: they exist only inside the three
  # runtime URLs, and `provision-roles` mints each login from the URL file. One
  # source of truth per role (SEC-C1, §10.1).
  managed_pg = var.external_database_host != ""

  # One switch, applied everywhere: the app URLs, Temporal's own settings, and
  # whether the bundled Postgres runs at all.
  pg_host     = local.managed_pg ? var.external_database_host : "postgres"
  pg_port     = local.managed_pg ? var.external_database_port : 5432
  pg_db       = local.managed_pg ? var.external_database_name : "tamtree"
  pg_owner    = local.managed_pg ? var.external_database_user : "tamtree"
  pg_owner_pw = local.managed_pg ? var.external_database_password : local.postgres_password

  # Managed providers require TLS; the bundled one has none to require.
  pg_query = local.managed_pg ? "?ssl=${var.external_database_sslmode}" : ""

  database_url         = "postgresql+asyncpg://${local.pg_owner}:${local.pg_owner_pw}@${local.pg_host}:${local.pg_port}/${local.pg_db}${local.pg_query}"
  database_url_runtime = "postgresql+asyncpg://tamtree_app:${random_password.app_role.result}@${local.pg_host}:${local.pg_port}/${local.pg_db}${local.pg_query}"
  engine_database_url  = "postgresql+asyncpg://tamtree_engine:${random_password.engine_role.result}@${local.pg_host}:${local.pg_port}/${local.pg_db}${local.pg_query}"
  threads_database_url = "postgresql+asyncpg://tamtree_threads:${random_password.threads_role.result}@${local.pg_host}:${local.pg_port}/${local.pg_db}${local.pg_query}"

  managed_pg_override = local.managed_pg ? templatefile("${path.module}/templates/managed-pg.yml.tftpl", {
    db_host                = var.external_database_host
    db_port                = var.external_database_port
    db_user                = var.external_database_user
    db_password            = var.external_database_password
    temporal_db            = "temporal"
    temporal_visibility_db = "temporal_visibility"
    # Temporal takes a boolean where the app takes an sslmode; deriving one
    # from the other keeps a single knob honest across both.
    sql_tls = var.external_database_sslmode != "disable" ? "true" : "false"
  }) : ""

  # `backup` needs a target; refusing here beats a stack that boots and quietly
  # never takes a backup.
  backup_enabled = var.enable_backup && var.restic_repository != ""

  compose_profiles = compact([
    var.enable_minio ? "minio" : "",
    local.backup_enabled ? "backup" : "",
  ])

  cloud_init = templatefile("${path.module}/templates/cloud-init.yaml.tftpl", {
    domain              = var.domain
    acme_email          = var.acme_email
    repo_url            = var.tamtree_repo_url
    ref                 = var.tamtree_ref
    image               = var.tamtree_image
    operator_user       = var.operator_user
    ssh_keys            = var.ssh_authorized_keys
    ssh_allowed_cidr    = var.ssh_allowed_cidr
    timezone            = var.timezone
    data_device         = var.data_device
    memory_limit        = var.memory_limit
    enable_minio        = var.enable_minio
    backup_enabled      = local.backup_enabled
    restic_repository   = var.restic_repository
    restic_env          = var.restic_env
    backup_schedule     = var.backup_schedule
    compose_profiles    = local.compose_profiles
    managed_pg          = local.managed_pg
    managed_pg_override = local.managed_pg_override

    root_key             = local.root_key
    jwt_secret           = local.jwt_secret
    postgres_password    = local.postgres_password
    database_url         = local.database_url
    database_url_runtime = local.database_url_runtime
    engine_database_url  = local.engine_database_url
    threads_database_url = local.threads_database_url
    minio_root_user      = "tamtree"
    minio_root_password  = random_password.minio.result
    restic_password      = random_password.restic.result
    grafana_password     = random_password.grafana.result
  })
}

resource "random_password" "root_key" {
  length  = 48
  special = false
}

resource "random_password" "jwt_secret" {
  length  = 48
  special = false
}

resource "random_password" "postgres" {
  length  = 32
  special = false
}

resource "random_password" "app_role" {
  length  = 24
  special = false
}

resource "random_password" "engine_role" {
  length  = 24
  special = false
}

resource "random_password" "threads_role" {
  length  = 24
  special = false
}

resource "random_password" "minio" {
  length  = 32
  special = false
}

# Encrypts the restic repository. Without it the backups cannot be read, which
# is the one failure a backup system must not have — the module README says to
# store it somewhere other than this state file.
resource "random_password" "restic" {
  length  = 48
  special = false
}

resource "random_password" "grafana" {
  length  = 24
  special = false
}
