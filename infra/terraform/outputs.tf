output "frontend_url" {
  description = "Public web app."
  value       = module.frontend.uri
}

output "gateway_url" {
  description = "Public API."
  value       = module.gateway.uri
}

output "documents_bucket" {
  description = "Bucket for the knowledge documents."
  value       = module.object_store.bucket
}
