# Knowledge documents (source PDFs, DOCX, Markdown). Versioned so a replaced
# circular can be restored; never public.

variable "name" {
  type = string
}

variable "region" {
  type = string
}

resource "google_storage_bucket" "documents" {
  name                        = var.name
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  versioning {
    enabled = true
  }
}

output "bucket" {
  value = google_storage_bucket.documents.name
}
