# BytePlus B-EXT-1 — IAM Bootstrap root variables.
# Credentials are NEVER committed (empty default keeps offline validate green).
variable "region" {
  type        = string
  description = "BytePlus region; ADF trust plane in Johor ap-southeast-1."
  default     = "ap-southeast-1"
}

variable "project" {
  type        = string
  description = "Deployment prefix; namespaces resources."
  default     = "adf-bext1"
}

# Required (no default): the account id is needed to form policy resource TRNs.
variable "account_id" {
  type        = string
  description = "BytePlus account id (verified 3000531536). Required, no default."
}

# The three operational identities this root creates; documented names, supplied
# by the owner/operator at apply (never committed as secrets).
variable "witness_service_user" {
  type    = string
  default = "adf-witness-svc"
}
variable "op_deploy_user" {
  type    = string
  default = "adf-op-deploy"
}
variable "verifier_user" {
  type    = string
  default = "adf-verifier"
}

# Provider credentials (NEVER committed; empty default for offline validate).
variable "byteplus_access_key" {
  type      = string
  default   = ""
  sensitive = true
}
variable "byteplus_secret_key" {
  type      = string
  default   = ""
  sensitive = true
}
