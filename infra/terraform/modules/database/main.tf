# Cloud SQL for PostgreSQL 16 on a private IP. The seed job creates the
# non-owner kv_app role and row-level security, as in docker-compose.

variable "name" {
  type = string
}

variable "region" {
  type = string
}

variable "tier" {
  type = string
}

variable "network_id" {
  type = string
}

variable "owner_password" {
  type      = string
  sensitive = true
}

resource "google_sql_database_instance" "this" {
  name             = "${var.name}-pg"
  region           = var.region
  database_version = "POSTGRES_16"

  settings {
    tier              = var.tier
    availability_type = "ZONAL"

    ip_configuration {
      ipv4_enabled    = false
      private_network = var.network_id
    }

    backup_configuration {
      enabled = true
    }
  }

  deletion_protection = true
}

resource "google_sql_database" "this" {
  name     = "kisanvaani"
  instance = google_sql_database_instance.this.name
}

resource "google_sql_user" "owner" {
  name     = "kisanvaani"
  instance = google_sql_database_instance.this.name
  password = var.owner_password
}

output "private_ip" {
  value = google_sql_database_instance.this.private_ip_address
}

output "database" {
  value = google_sql_database.this.name
}

output "owner_user" {
  value = google_sql_user.owner.name
}
