# Backing services: RDS PostgreSQL, ElastiCache Redis, S3.
#
# Raw resources here rather than community modules, unlike the VPC and cluster.
# The difference is not consistency for its own sake — a database instance and a
# bucket are a handful of arguments each, and the ones that matter (encryption,
# retention, deletion protection, who may connect) are exactly the ones worth
# reading in the diff rather than inferring from a module's defaults.

data "aws_caller_identity" "current" {}

locals {
  bucket_name = var.bucket_name != "" ? var.bucket_name : "${var.name}-objects-${data.aws_caller_identity.current.account_id}"

  # The chart's ServiceAccount, named the way the chart names it. IRSA binds a
  # role to this exact namespace/name pair, so a rename in either place breaks
  # object access with a permission error rather than a missing-role one.
  service_account_name = var.name
}

# -- Passwords ----------------------------------------------------------------
#
# SEC-C1: the app connects as non-owner NOBYPASSRLS roles so Row-Level Security
# actually enforces tenant isolation. The owner runs migrations and owns the
# schema; the three runtime logins are minted by the chart's provision-roles Job
# using the passwords below, which is why they are generated here and passed in.

resource "random_password" "db_owner" {
  length  = 32
  special = false # RDS rejects '/', '@', '"' and space in a master password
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

# -- RDS PostgreSQL -----------------------------------------------------------

resource "aws_db_subnet_group" "this" {
  name       = "${var.name}-db"
  subnet_ids = module.vpc.private_subnets
}

resource "aws_security_group" "db" {
  name        = "${var.name}-db"
  description = "Postgres, reachable from the cluster's nodes and nothing else"
  vpc_id      = module.vpc.vpc_id

  tags = { Name = "${var.name}-db" }
}

resource "aws_vpc_security_group_ingress_rule" "db_from_nodes" {
  security_group_id            = aws_security_group.db.id
  description                  = "Postgres from the EKS node group"
  referenced_security_group_id = module.eks.node_security_group_id
  from_port                    = 5432
  to_port                      = 5432
  ip_protocol                  = "tcp"
}

resource "aws_db_parameter_group" "this" {
  name_prefix = "${var.name}-pg-"
  family      = "postgres${split(".", var.postgres_version)[0]}"

  # Refuse unencrypted connections. The instance is in a private subnet behind a
  # security group, but "private network" is not a transport-security argument —
  # every credential in this stack crosses this connection.
  parameter {
    name  = "rds.force_ssl"
    value = "1"
  }

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_db_instance" "this" {
  identifier     = "${var.name}-pg"
  engine         = "postgres"
  engine_version = var.postgres_version
  instance_class = var.db_instance_class

  # pgvector needs no shared_preload_libraries entry on RDS — `CREATE EXTENSION
  # vector` is enough and the migrations issue it. What it does need is a recent
  # enough minor: the app builds HNSW indexes and uses `halfvec`, both pgvector
  # >= 0.7, and older 16.x minors ship 0.5. See the postgres_version variable.
  allocated_storage     = var.db_allocated_storage
  max_allocated_storage = var.db_max_allocated_storage
  storage_type          = "gp3"
  storage_encrypted     = true

  db_name  = var.db_name
  username = var.db_username
  password = random_password.db_owner.result
  port     = 5432

  db_subnet_group_name   = aws_db_subnet_group.this.name
  vpc_security_group_ids = [aws_security_group.db.id]
  parameter_group_name   = aws_db_parameter_group.this.name
  publicly_accessible    = false

  multi_az                = var.db_multi_az
  backup_retention_period = var.db_backup_retention_days
  backup_window           = "02:00-03:00"
  maintenance_window      = "Sun:03:30-Sun:04:30"

  auto_minor_version_upgrade = true
  deletion_protection        = var.db_deletion_protection

  # A final snapshot on delete, unless deletion protection is off — in which
  # case the operator has already said this database is disposable.
  skip_final_snapshot       = !var.db_deletion_protection
  final_snapshot_identifier = var.db_deletion_protection ? "${var.name}-pg-final-${formatdate("YYYYMMDDhhmmss", timestamp())}" : null

  # Free tier: 7 days of Performance Insights costs nothing and is the
  # difference between diagnosing a slow flow and guessing at it.
  performance_insights_enabled          = true
  performance_insights_retention_period = 7

  enabled_cloudwatch_logs_exports = ["postgresql"]

  lifecycle {
    # timestamp() in final_snapshot_identifier changes on every plan, and it is
    # only ever read at deletion — without this, every plan shows a replacement.
    ignore_changes = [final_snapshot_identifier]
  }
}

# -- ElastiCache Redis --------------------------------------------------------
#
# Redis here is a cache and a lock, not a datastore: nothing in it needs to
# survive a failover, which is why this is a single node rather than a
# replication group.

resource "aws_elasticache_subnet_group" "this" {
  name       = "${var.name}-cache"
  subnet_ids = module.vpc.private_subnets
}

resource "aws_security_group" "cache" {
  name        = "${var.name}-cache"
  description = "Redis, reachable from the cluster's nodes and nothing else"
  vpc_id      = module.vpc.vpc_id

  tags = { Name = "${var.name}-cache" }
}

resource "aws_vpc_security_group_ingress_rule" "cache_from_nodes" {
  security_group_id            = aws_security_group.cache.id
  description                  = "Redis from the EKS node group"
  referenced_security_group_id = module.eks.node_security_group_id
  from_port                    = 6379
  to_port                      = 6379
  ip_protocol                  = "tcp"
}

resource "aws_elasticache_cluster" "this" {
  cluster_id           = "${var.name}-cache"
  engine               = "redis"
  engine_version       = var.cache_engine_version
  node_type            = var.cache_node_type
  num_cache_nodes      = 1
  parameter_group_name = "default.redis7"
  port                 = 6379

  subnet_group_name  = aws_elasticache_subnet_group.this.name
  security_group_ids = [aws_security_group.cache.id]

  # A single node has no maintenance-window failover to schedule around, but
  # engine patching still happens and is better at 4am than at noon.
  maintenance_window = "sun:04:30-sun:05:30"
}

# -- S3 -----------------------------------------------------------------------

resource "aws_s3_bucket" "objects" {
  bucket        = local.bucket_name
  force_destroy = var.bucket_force_destroy
}

resource "aws_s3_bucket_public_access_block" "objects" {
  bucket = aws_s3_bucket.objects.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "objects" {
  bucket = aws_s3_bucket.objects.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_versioning" "objects" {
  bucket = aws_s3_bucket.objects.id

  versioning_configuration {
    status = var.bucket_versioning ? "Enabled" : "Suspended"
  }
}

# Versioning without expiry is a bill that only grows: every overwrite and every
# delete keeps the old bytes forever. This expires noncurrent versions after 90
# days, which keeps the recover-from-a-bad-flow window that versioning is for
# without keeping it for the life of the account.
resource "aws_s3_bucket_lifecycle_configuration" "objects" {
  count  = var.bucket_versioning ? 1 : 0
  bucket = aws_s3_bucket.objects.id

  rule {
    id     = "expire-noncurrent-versions"
    status = "Enabled"

    filter {}

    noncurrent_version_expiration {
      noncurrent_days = 90
    }

    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }

  depends_on = [aws_s3_bucket_versioning.objects]
}

# -- IRSA for the application -------------------------------------------------
#
# The app's identity for S3 is a role assumed through the cluster's OIDC
# provider by one specific ServiceAccount. No access key exists, so none can
# leak, be committed, or need rotating. The chart cooperates: since P7 it emits
# no AWS_* environment variables when it has no real credential, which is what
# lets boto3's default chain reach the web identity token.

data "aws_iam_policy_document" "app_s3" {
  statement {
    sid    = "BucketLevel"
    effect = "Allow"
    actions = [
      "s3:ListBucket",
      "s3:GetBucketLocation",
    ]
    resources = [aws_s3_bucket.objects.arn]
  }

  statement {
    sid    = "ObjectLevel"
    effect = "Allow"
    actions = [
      "s3:GetObject",
      "s3:PutObject",
      "s3:DeleteObject",
      "s3:AbortMultipartUpload",
    ]
    resources = ["${aws_s3_bucket.objects.arn}/*"]
  }
}

resource "aws_iam_policy" "app_s3" {
  name        = "${var.name}-app-s3"
  description = "Tamtree object store access, scoped to one bucket"
  policy      = data.aws_iam_policy_document.app_s3.json
}

module "app_irsa" {
  source  = "terraform-aws-modules/iam/aws//modules/iam-role-for-service-accounts"
  version = "~> 6.6"

  name = "${var.name}-app"

  policies = {
    s3 = aws_iam_policy.app_s3.arn
  }

  oidc_providers = {
    main = {
      provider_arn = module.eks.oidc_provider_arn
      # Scoped to this one ServiceAccount: any other pod in the cluster
      # presenting its own token is refused by the trust policy, not by the
      # permission policy.
      namespace_service_accounts = ["${var.namespace}:${local.service_account_name}"]
    }
  }
}
