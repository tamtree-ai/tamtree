# GKE cluster and one node pool.

resource "google_container_cluster" "this" {
  name = var.name

  # Zonal by default. `location` is what decides: a zone gives a zonal cluster,
  # a region gives a regional one. See the `regional` variable for what that
  # actually costs — it is nodes, not the control plane.
  location = var.regional ? var.region : var.zone

  network    = google_compute_network.this.id
  subnetwork = google_compute_subnetwork.this.id

  # The cluster is created with a default node pool that this stack does not
  # want, and Google's API offers no way to create one without it. Removing it
  # immediately is the documented pattern, not a hack.
  remove_default_node_pool = true
  initial_node_count       = 1

  deletion_protection = false

  release_channel {
    channel = var.release_channel
  }

  min_master_version = var.kubernetes_version != "" ? var.kubernetes_version : null

  ip_allocation_policy {
    cluster_secondary_range_name  = "pods"
    services_secondary_range_name = "services"
  }

  private_cluster_config {
    enable_private_nodes = true
    # The control plane keeps a public endpoint so `tofu apply` and the Helm
    # provider can reach it. A fully private control plane needs a bastion or a
    # VPN, and a stack that installs Helm charts into a cluster it cannot reach
    # is not useful — narrow master_authorized_cidr instead.
    enable_private_endpoint = false
    master_ipv4_cidr_block  = "172.16.0.0/28"
  }

  master_authorized_networks_config {
    cidr_blocks {
      cidr_block   = var.master_authorized_cidr
      display_name = "operators"
    }
  }

  # Workload Identity. Note what it is and is not used for here: the object
  # store is reached over GCS's S3-compatible API with HMAC keys, which cannot
  # use Workload Identity (see data.tf). This is enabled anyway because it is
  # the mechanism anything else — Cloud SQL proxy, Secret Manager, an operator's
  # own workloads — will want, and turning it on later means recreating node
  # pools.
  workload_identity_config {
    workload_pool = "${var.project_id}.svc.id.goog"
  }

  addons_config {
    http_load_balancing {
      # ingress-nginx provisions the load balancer, so GKE's own Ingress
      # controller would only compete for the same Ingress objects.
      disabled = true
    }
    horizontal_pod_autoscaling {
      # KEDA drives worker scaling, and KEDA needs the HPA machinery — it
      # creates HPAs under its ScaledObjects rather than replacing them.
      disabled = false
    }
  }

  resource_labels = merge({
    "managed-by" = "opentofu"
  }, var.labels)

  lifecycle {
    ignore_changes = [
      # The initial pool is removed above; its count drifting is not a diff
      # worth showing on every plan.
      initial_node_count,
    ]
  }
}

resource "google_container_node_pool" "default" {
  name     = "default"
  cluster  = google_container_cluster.this.id
  location = google_container_cluster.this.location

  # Per zone. On a regional cluster this is multiplied by the region's zone
  # count — the single most common surprise on a GKE bill.
  node_count = var.node_count

  autoscaling {
    min_node_count = var.node_min_count
    max_node_count = var.node_max_count
  }

  management {
    auto_repair  = true
    auto_upgrade = true
  }

  node_config {
    machine_type = var.node_machine_type
    disk_size_gb = var.node_disk_size
    disk_type    = var.node_disk_type

    service_account = google_service_account.nodes.email
    oauth_scopes    = ["https://www.googleapis.com/auth/cloud-platform"]

    # GKE_METADATA is what makes Workload Identity work on this pool; without
    # it, pods can read the node's own service-account token from the metadata
    # server, which is a privilege escalation rather than an identity.
    workload_metadata_config {
      mode = "GKE_METADATA"
    }

    labels = {
      "tamtree.io/pool" = "default"
    }

    shielded_instance_config {
      enable_secure_boot          = true
      enable_integrity_monitoring = true
    }
  }

  lifecycle {
    ignore_changes = [
      # Autoscaling owns this after creation; leaving it in the diff means
      # every plan proposes scaling the cluster back to its initial size.
      node_count,
    ]
  }
}

# Nodes run as a dedicated account with the minimum roles, rather than the
# project's default compute service account — which is an Editor on the whole
# project and is what "the cluster was compromised and so was everything else"
# usually turns out to mean.
resource "google_service_account" "nodes" {
  account_id   = "${var.name}-nodes"
  display_name = "Tamtree GKE nodes"
}

resource "google_project_iam_member" "nodes" {
  for_each = toset([
    "roles/logging.logWriter",
    "roles/monitoring.metricWriter",
    "roles/monitoring.viewer",
    "roles/artifactregistry.reader",
  ])

  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.nodes.email}"
}
