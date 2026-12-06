# KisanVaani on Google Cloud (P47). Not applied: `terraform validate` runs in CI.
#
# The same services as docker-compose.yml: frontend and gateway are public; every
# other service is reachable only inside the VPC (ingress INTERNAL_ONLY) and is
# protected by the caller's JWT, exactly as in compose. Postgres (Cloud SQL) and
# Redis (Memorystore) use private IPs; Qdrant runs on a small VM with a
# persistent disk; provider keys live in Secret Manager.

locals {
  image = { for s in ["gateway", "orchestrator", "data-service", "rag-service", "safety-service", "speech", "vision-service", "frontend"] :
  s => "${var.image_registry}/${s}:${var.image_tag}" }

  common_env = { FIXED_NOW = var.fixed_now }
  jwt        = { JWT_SECRET = module.secrets.ids["jwt-secret"] }
  postgres = {
    POSTGRES_HOST = module.database.private_ip
    POSTGRES_PORT = "5432"
    POSTGRES_DB   = module.database.database
    POSTGRES_USER = module.database.owner_user
  }
  redis_url = "redis://${module.cache.host}:${module.cache.port}/0"
}

resource "google_service_account" "runtime" {
  account_id   = "${var.name}-runtime"
  display_name = "KisanVaani services"
}

resource "google_project_iam_member" "runtime_secrets" {
  project = var.project_id
  role    = "roles/secretmanager.secretAccessor"
  member  = "serviceAccount:${google_service_account.runtime.email}"
}

resource "google_project_iam_member" "runtime_sql" {
  project = var.project_id
  role    = "roles/cloudsql.client"
  member  = "serviceAccount:${google_service_account.runtime.email}"
}

module "network" {
  source = "./modules/network"
  name   = var.name
  region = var.region
}

module "secrets" {
  source = "./modules/secrets"
  # Values for the provider keys are added out of band (gcloud secrets versions add);
  # the JWT secret and database passwords are generated.
  names     = ["jwt-secret", "demo-otp", "gemini-api-key", "deepgram-api-key", "sarvam-api-key", "db-password", "app-db-password"]
  generated = ["jwt-secret", "db-password", "app-db-password"]
}

module "database" {
  source         = "./modules/database"
  name           = var.name
  region         = var.region
  tier           = var.db_tier
  network_id     = module.network.network_id
  owner_password = module.secrets.generated_values["db-password"]
  depends_on     = [module.network]
}

module "cache" {
  source     = "./modules/cache"
  name       = var.name
  region     = var.region
  network_id = module.network.network_id
  depends_on = [module.network]
}

module "object_store" {
  source = "./modules/object_store"
  name   = "${var.project_id}-${var.name}-documents"
  region = var.region
}

module "vector_db" {
  source     = "./modules/vector_db"
  name       = "${var.name}-qdrant"
  zone       = "${var.region}-a"
  subnetwork = module.network.subnetwork_id
}

# --- one-shot jobs: load the data pack, then index the documents --------------

module "seed_job" {
  source          = "./modules/container_job"
  name            = "${var.name}-seed"
  region          = var.region
  image           = local.image["data-service"]
  command         = ["python", "-m", "app.seed.load"]
  service_account = google_service_account.runtime.email
  vpc_connector   = module.network.connector_id
  env             = merge(local.common_env, local.postgres, { APP_DB_USER = "kv_app", DATA_PACK_DIR = "/app/data-pack" })
  secret_env = {
    POSTGRES_PASSWORD = module.secrets.ids["db-password"]
    APP_DB_PASSWORD   = module.secrets.ids["app-db-password"]
  }
}

module "ingest_job" {
  source          = "./modules/container_job"
  name            = "${var.name}-ingest"
  region          = var.region
  image           = local.image["rag-service"]
  command         = ["python", "-m", "app.ingest"]
  service_account = google_service_account.runtime.email
  vpc_connector   = module.network.connector_id
  env             = merge(local.common_env, { QDRANT_URL = module.vector_db.url, KNOWLEDGE_DIR = "/knowledge" })
  secret_env      = { GEMINI_API_KEY = module.secrets.ids["gemini-api-key"] }
}

# --- services ------------------------------------------------------------------

module "data_service" {
  source          = "./modules/container_app"
  name            = "${var.name}-data"
  region          = var.region
  image           = local.image["data-service"]
  port            = 8082
  service_account = google_service_account.runtime.email
  vpc_connector   = module.network.connector_id
  env             = merge(local.common_env, local.postgres, { POSTGRES_USER = "kv_app", REDIS_URL = local.redis_url })
  secret_env      = merge(local.jwt, { POSTGRES_PASSWORD = module.secrets.ids["app-db-password"] })
}

module "rag_service" {
  source          = "./modules/container_app"
  name            = "${var.name}-rag"
  region          = var.region
  image           = local.image["rag-service"]
  port            = 8083
  memory          = "2Gi"
  service_account = google_service_account.runtime.email
  vpc_connector   = module.network.connector_id
  env             = merge(local.common_env, { QDRANT_URL = module.vector_db.url, RAG_MIN_SCORE = "0.35" })
  secret_env      = merge(local.jwt, { GEMINI_API_KEY = module.secrets.ids["gemini-api-key"] })
}

module "safety_service" {
  source          = "./modules/container_app"
  name            = "${var.name}-safety"
  region          = var.region
  image           = local.image["safety-service"]
  port            = 8084
  service_account = google_service_account.runtime.email
  vpc_connector   = module.network.connector_id
  env             = { DATA_SERVICE_URL = module.data_service.uri, CONFIDENCE_MIN = "0.60" }
  secret_env      = local.jwt
}

module "speech" {
  source          = "./modules/container_app"
  name            = "${var.name}-speech"
  region          = var.region
  image           = local.image["speech"]
  port            = 8085
  service_account = google_service_account.runtime.email
  vpc_connector   = module.network.connector_id
  env             = {}
  secret_env = merge(local.jwt, {
    DEEPGRAM_API_KEY = module.secrets.ids["deepgram-api-key"]
    SARVAM_API_KEY   = module.secrets.ids["sarvam-api-key"]
  })
}

module "vision_service" {
  source          = "./modules/container_app"
  name            = "${var.name}-vision"
  region          = var.region
  image           = local.image["vision-service"]
  port            = 8086
  service_account = google_service_account.runtime.email
  vpc_connector   = module.network.connector_id
  env             = { VISION_MODEL = "gemini-2.5-flash" }
  secret_env      = merge(local.jwt, { GEMINI_API_KEY = module.secrets.ids["gemini-api-key"] })
}

module "orchestrator" {
  source          = "./modules/container_app"
  name            = "${var.name}-orchestrator"
  region          = var.region
  image           = local.image["orchestrator"]
  port            = 8081
  service_account = google_service_account.runtime.email
  vpc_connector   = module.network.connector_id
  env = merge(local.common_env, {
    DATA_SERVICE_URL   = module.data_service.uri
    RAG_SERVICE_URL    = module.rag_service.uri
    SAFETY_SERVICE_URL = module.safety_service.uri
    VISION_SERVICE_URL = module.vision_service.uri
    CONFIDENCE_MIN     = "0.60"
  })
  secret_env = {}
}

module "gateway" {
  source          = "./modules/container_app"
  name            = "${var.name}-gateway"
  region          = var.region
  image           = local.image["gateway"]
  port            = 8080
  public          = true
  min_instances   = var.public_min_instances
  service_account = google_service_account.runtime.email
  vpc_connector   = module.network.connector_id
  env = merge(local.common_env, local.postgres, {
    REDIS_URL          = local.redis_url
    ORCHESTRATOR_URL   = module.orchestrator.uri
    DATA_SERVICE_URL   = module.data_service.uri
    SPEECH_SERVICE_URL = module.speech.uri
  })
  secret_env = merge(local.jwt, {
    DEMO_OTP          = module.secrets.ids["demo-otp"]
    POSTGRES_PASSWORD = module.secrets.ids["db-password"]
  })
}

module "frontend" {
  source          = "./modules/container_app"
  name            = "${var.name}-frontend"
  region          = var.region
  image           = local.image["frontend"]
  port            = 3000
  public          = true
  min_instances   = var.public_min_instances
  service_account = google_service_account.runtime.email
  vpc_connector   = module.network.connector_id
  env             = { GATEWAY_URL = module.gateway.uri }
  secret_env      = {}
}
