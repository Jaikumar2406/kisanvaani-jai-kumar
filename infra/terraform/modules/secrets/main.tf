# Secret Manager entries. Provider keys are added out of band; the names listed
# in `generated` get a random value created here (JWT secret, DB passwords).

variable "names" {
  type = list(string)
}

variable "generated" {
  type    = list(string)
  default = []
}

resource "google_secret_manager_secret" "this" {
  for_each  = toset(var.names)
  secret_id = each.value

  replication {
    auto {}
  }
}

resource "random_password" "generated" {
  for_each = toset(var.generated)
  length   = 32
  special  = false
}

resource "google_secret_manager_secret_version" "generated" {
  for_each    = toset(var.generated)
  secret      = google_secret_manager_secret.this[each.value].id
  secret_data = random_password.generated[each.value].result
}

output "ids" {
  description = "Secret id per name, for Cloud Run secret environment variables."
  value       = { for name, secret in google_secret_manager_secret.this : name => secret.secret_id }
}

output "generated_values" {
  value     = { for name, password in random_password.generated : name => password.result }
  sensitive = true
}
