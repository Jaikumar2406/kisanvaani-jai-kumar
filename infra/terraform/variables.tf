variable "project_id" {
  description = "Google Cloud project to deploy into."
  type        = string
}

variable "region" {
  description = "Region for every regional resource. Mumbai keeps latency low for farmers in India."
  type        = string
  default     = "asia-south1"
}

variable "name" {
  description = "Prefix for resource names."
  type        = string
  default     = "kisanvaani"
}

variable "image_registry" {
  description = "Artifact Registry path holding the service images, e.g. asia-south1-docker.pkg.dev/PROJECT/kisanvaani."
  type        = string
}

variable "image_tag" {
  description = "Image tag to deploy (CI pushes images only on git tags)."
  type        = string
  default     = "latest"
}

variable "fixed_now" {
  description = "Fixed clock for the assignment evaluation."
  type        = string
  default     = "2026-12-01T21:30:00+05:30"
}

variable "public_min_instances" {
  description = "Warm instances for the public frontend and gateway (0 = scale to zero)."
  type        = number
  default     = 1
}

variable "db_tier" {
  description = "Cloud SQL machine tier."
  type        = string
  default     = "db-g1-small"
}
