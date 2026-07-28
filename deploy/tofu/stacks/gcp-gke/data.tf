# Backing services: Cloud SQL PostgreSQL, Memorystore Redis, GCS.

locals {
  bucket_name          = var.bucket_name != "" ? var.bucket_name : "${var.name}-objects-${var.project_id}"
  service_account_name = var.name
}

# -- Passwords ----------------------------------------------------------------

resource "random_password" "db_owner" {
  length  = 32
  special = false
}

resource "random_password" "db_app" {
  length  = 32
  special = false
}

resource "random_password" "db_engine" {
  length  = 32
  special = false
}

resource "random_password" "db_threads" {
  length  = 32
  special = false
}

# -- Cloud SQL ----------------------------------------------------------------

resource "google_sql_database_instance" "this" {
  name             = "${var.name}-pg"
  database_version = var.postgres_version
  region           = var.region

  deletion_protection = var.db_deletion_protection

  settings {
    tier              = var.db_tier
    availability_type = var.db_availability_type
    disk_size         = var.db_disk_size
    disk_type         = "PD_SSD"
    disk_autoresize   = true

    ip_configuration {
      # No public IP. The cluster reaches it over the private-services peering
      # built in network.tf.
      ipv4_enabled                                  = false
      private_network                               = google_compute_network.this.id
      enable_private_path_for_google_cloud_services = true
      ssl_mode                                      = "ENCRYPTED_ONLY"
    }

    backup_configuration {
      enabled                        = true
      start_time                     = "02:00"
      point_in_time_recovery_enabled = true
      transaction_log_retention_days = 7
    }

    maintenance_window {
      day  = 7 # Sunday
      hour = 3
    }

    insights_config {
      query_insights_enabled = true
    }
  }

  # The peering has to exist before an instance can be given a private address.
  depends_on = [google_service_networking_connection.private_services]
}

resource "google_sql_user" "owner" {
  name     = var.db_username
  instance = google_sql_database_instance.this.name
  password = random_password.db_owner.result
}

resource "google_sql_database" "app" {
  name     = var.db_name
  instance = google_sql_database_instance.this.name
}

# Temporal's two databases, created here rather than by Temporal itself.
#
# The module can issue CREATE DATABASE, and on RDS it does. On Cloud SQL the
# owner user is not a real superuser, and whether it may create databases
# depends on grants that vary — so this creates them explicitly and tells the
# module not to. Deterministic beats "probably has CREATEDB".
resource "google_sql_database" "temporal" {
  count = var.temporal_mode == "self_hosted" ? 1 : 0

  name     = "temporal"
  instance = google_sql_database_instance.this.name
}

resource "google_sql_database" "temporal_visibility" {
  count = var.temporal_mode == "self_hosted" ? 1 : 0

  name     = "temporal_visibility"
  instance = google_sql_database_instance.this.name
}

# -- Memorystore --------------------------------------------------------------

resource "google_redis_instance" "this" {
  name           = "${var.name}-cache"
  tier           = var.redis_tier
  memory_size_gb = var.redis_memory_gb
  region         = var.region

  authorized_network = google_compute_network.this.id
  connect_mode       = "PRIVATE_SERVICE_ACCESS"
  redis_version      = "REDIS_7_0"

  depends_on = [google_service_networking_connection.private_services]
}

# -- Object store -------------------------------------------------------------
#
# ⚠️ Read this before assuming Workload Identity covers the bucket. It does not,
# and the reason is in the application rather than in GCP.
#
# Tamtree's object store speaks **S3** — `boto3` is the only client in the tree,
# and there is no `google-cloud-storage` anywhere. GCS is reachable that way,
# over its S3-compatible XML API, but that API authenticates with **HMAC keys**
# (an access key id and a secret, signed SigV4). Workload Identity issues OAuth
# tokens for Google APIs; boto3 cannot present one, and the XML API would not
# accept it.
#
# So on GKE the object store uses a key, and that is a property of the
# application rather than a shortcut taken here. The key belongs to a dedicated
# service account with access to exactly one bucket, and it is the only static
# credential this stack creates.
#
# The alternatives, if a keyless object store matters more than staying on GCP:
# point config.objectStore at real S3 with a cross-cloud role, or add a GCS
# client to the application.

resource "google_storage_bucket" "objects" {
  name     = local.bucket_name
  location = var.region
  project  = var.project_id

  force_destroy               = var.bucket_force_destroy
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  versioning {
    enabled = var.bucket_versioning
  }

  dynamic "lifecycle_rule" {
    # Versioning without expiry is a bill that only grows: every overwrite and
    # every delete keeps the old bytes forever.
    for_each = var.bucket_versioning ? [1] : []

    content {
      action {
        type = "Delete"
      }
      condition {
        days_since_noncurrent_time = 90
        with_state                 = "ARCHIVED"
      }
    }
  }

  lifecycle_rule {
    action {
      type = "AbortIncompleteMultipartUpload"
    }
    condition {
      age = 7
    }
  }

  labels = var.labels
}

resource "google_service_account" "objects" {
  account_id   = "${var.name}-objects"
  display_name = "Tamtree object store (S3-compatible access)"
}

resource "google_storage_bucket_iam_member" "objects" {
  bucket = google_storage_bucket.objects.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.objects.email}"
}

# The HMAC key. This is the static credential the paragraph above explains.
# Rotating it means creating a new one, rolling the release, then deleting the
# old — `tofu taint` on this resource does the first half.
resource "google_storage_hmac_key" "objects" {
  service_account_email = google_service_account.objects.email
}

# -- Workload Identity for the app --------------------------------------------
#
# Bound even though the bucket does not use it, because it is what any future
# Google API access will need and because enabling it later means recreating
# node pools. It grants nothing today beyond an identity.

resource "google_service_account" "app" {
  account_id   = "${var.name}-app"
  display_name = "Tamtree application"
}

resource "google_service_account_iam_member" "app_workload_identity" {
  service_account_id = google_service_account.app.name
  role               = "roles/iam.workloadIdentityUser"
  # Scoped to one Kubernetes ServiceAccount: any other pod presenting its own
  # token is refused by the binding, not by a permission check.
  member = "serviceAccount:${var.project_id}.svc.id.goog[${var.namespace}/${local.service_account_name}]"
}
