# Todos los valores los escribe `cloud.mjs` en `cloud.auto.tfvars.json`, que Git ignora.
variable "region" { type = string }
variable "account_id" { type = string }
variable "alert_email" { type = string }
variable "allowed_ips" { type = list(string) }
variable "mode" { type = string }
variable "image" { type = string }
variable "page_manifest" { type = string }
variable "shared_database" { type = object({ host = string, resource_id = string }) }
variable "off_at" { type = string }
# Las claves del proyecto que están guardadas en Parameter Store. Cuáles puede usar, en `project.json`.
variable "secrets" { type = map(string) }
