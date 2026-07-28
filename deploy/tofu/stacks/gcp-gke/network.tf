# VPC, subnet, Cloud NAT, and the private-services connection Cloud SQL needs.
#
# Hand-rolled rather than via a community module, unlike the EKS stack's VPC.
# The asymmetry is not carelessness: GCP's networking model does most of the
# work an AWS VPC module exists to do. There are no per-AZ subnets and no route
# tables to maintain — a subnet is regional, and secondary ranges give the
# cluster its pod and service addresses. What is left fits on one screen.

resource "google_compute_network" "this" {
  name                    = "${var.name}-vpc"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "this" {
  name          = "${var.name}-subnet"
  network       = google_compute_network.this.id
  region        = var.region
  ip_cidr_range = var.subnet_cidr

  # VPC-native cluster: pods and services get real VPC addresses out of these
  # secondary ranges rather than a routes-based overlay.
  secondary_ip_range {
    range_name    = "pods"
    ip_cidr_range = var.pods_cidr
  }

  secondary_ip_range {
    range_name    = "services"
    ip_cidr_range = var.services_cidr
  }

  # Without this, a private node's outbound request to the Google APIs it needs
  # (Artifact Registry, logging) has no route.
  private_ip_google_access = true
}

# Nodes have no external addresses, so everything outbound — model provider
# calls, image pulls from GHCR, webhooks out — goes through Cloud NAT.
resource "google_compute_router" "this" {
  name    = "${var.name}-router"
  region  = var.region
  network = google_compute_network.this.id
}

resource "google_compute_router_nat" "this" {
  name   = "${var.name}-nat"
  router = google_compute_router.this.name
  region = var.region

  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "ALL_SUBNETWORKS_ALL_IP_RANGES"

  log_config {
    enable = true
    filter = "ERRORS_ONLY"
  }
}

# -- Private services access --------------------------------------------------
#
# Cloud SQL with a private IP does not live in your VPC. It lives in a Google-
# managed one, peered with yours, and the peering needs a range reserved on your
# side for Google to allocate out of. This is the step that is easy to miss and
# whose absence produces a Cloud SQL instance you cannot reach.

resource "google_compute_global_address" "private_services" {
  name          = "${var.name}-private-services"
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 16
  network       = google_compute_network.this.id
}

resource "google_service_networking_connection" "private_services" {
  network                 = google_compute_network.this.id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.private_services.name]
}
