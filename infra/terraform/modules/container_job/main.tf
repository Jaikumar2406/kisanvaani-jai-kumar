# A Cloud Run job for the one-shot steps (seed the database, index documents).

variable "name" {
  type = string
}

variable "region" {
  type = string
}

variable "image" {
  type = string
}

variable "command" {
  type = list(string)
}

variable "service_account" {
  type = string
}

variable "vpc_connector" {
  type = string
}

variable "env" {
  type = map(string)
}

variable "secret_env" {
  type = map(string)
}

resource "google_cloud_run_v2_job" "this" {
  name     = var.name
  location = var.region

  template {
    template {
      service_account = var.service_account
      max_retries     = 1

      vpc_access {
        connector = var.vpc_connector
        egress    = "PRIVATE_RANGES_ONLY"
      }

      containers {
        image   = var.image
        command = var.command

        dynamic "env" {
          for_each = var.env
          content {
            name  = env.key
            value = env.value
          }
        }

        dynamic "env" {
          for_each = var.secret_env
          content {
            name = env.key
            value_source {
              secret_key_ref {
                secret  = env.value
                version = "latest"
              }
            }
          }
        }
      }
    }
  }
}

output "name" {
  value = google_cloud_run_v2_job.this.name
}
