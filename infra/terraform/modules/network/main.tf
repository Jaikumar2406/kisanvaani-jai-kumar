# Private network: one subnet, a Serverless VPC connector so Cloud Run reaches
# private IPs, and private services access for Cloud SQL and Memorystore.

variable "name" {
  type = string
}

variable "region" {
  type = string
}

resource "google_compute_network" "this" {
  name                    = var.name
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "this" {
  name          = "${var.name}-subnet"
  region        = var.region
  network       = google_compute_network.this.id
  ip_cidr_range = "10.10.0.0/24"
}

resource "google_vpc_access_connector" "this" {
  name          = "${var.name}-conn"
  region        = var.region
  network       = google_compute_network.this.name
  ip_cidr_range = "10.8.0.0/28"
}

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

# Qdrant's port is reachable only from inside the VPC (including the connector).
resource "google_compute_firewall" "qdrant" {
  name          = "${var.name}-qdrant-internal"
  network       = google_compute_network.this.name
  source_ranges = ["10.10.0.0/24", "10.8.0.0/28"]
  target_tags   = ["qdrant"]

  allow {
    protocol = "tcp"
    ports    = ["6333"]
  }
}

output "network_id" {
  value = google_compute_network.this.id
}

output "subnetwork_id" {
  value = google_compute_subnetwork.this.id
}

output "connector_id" {
  value = google_vpc_access_connector.this.id
}
