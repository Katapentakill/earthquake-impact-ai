# El Monitor en AWS. Las piezas largas están en el repositorio `cloud-modules`; aquí solo dice qué necesita.
#   node ../cloud-modules/cloud.mjs up . --modo=portafolio
terraform {
  required_version = ">= 1.17"
  required_providers {
    aws = { source = "hashicorp/aws", version = "6.75.0" }
  }
  backend "s3" {
    encrypt      = true
    use_lockfile = true
  }
}
provider "aws" {
  region              = var.region
  allowed_account_ids = [var.account_id]
  default_tags { tags = { project = "monitor", managed-by = "terraform" } }
}

module "app" {
  source          = "git::https://github.com/Katapentakill/cloud-modules.git//modules/app?ref=v1.0.2"
  name            = "monitor"
  mode            = var.mode
  region          = var.region
  account_id      = var.account_id
  alert_email     = var.alert_email
  allowed_ips     = var.allowed_ips
  image           = var.image
  page_manifest   = var.page_manifest
  shared_database = var.shared_database
  off_at          = var.off_at
  protected       = var.off_at == null
  server_paths    = ["/api/*", "/health", "/ws"]
  # Una vez al día aunque nadie entre, para que la primera visita no encuentre tanto por hacer.
  refresh = "rate(1 day)"
  # La clave de Hugging Face es opcional: si no está guardada con ese nombre, el impacto se estima por reglas.
  secrets = { HUGGINGFACE_API_TOKEN = "/monitor/huggingface" }
  environment = {
    REFRESH            = var.mode == "portafolio" ? "visit" : "loop"
    AI_TIMEOUT_SECONDS = "40"
    AI_DAILY_LIMIT     = "50"
  }
}

output "url" { value = module.app.url }
