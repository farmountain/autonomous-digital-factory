# BytePlus B-EXT-1 Terraform — provider configuration

# Region: Johor (ap-southeast-1) — ADF external trust plane regional boundary.
# Credentials are NEVER written here. The operator's environment supplies them
# (BYTEPLUS_ACCESS_KEY / BYTEPLUS_SECRET_KEY, or a profile / assume-role) at
# apply time — this file is credential-free by construction.

terraform {
  required_version = ">= 1.5.0, < 2.0.0"
  required_providers {
    byteplus = {
      source  = "byteplus-sdk/byteplus"
      version = "0.0.25" # legacy IaaS provider (193 resources) — maintained state; see coverage doc
    }
    bytepluscc = {
      source  = "byteplus-sdk/bytepluscc"
      version = "0.0.1" # Cloud Control provider (3 resources) — future path
    }
  }
}

provider "byteplus" {
  region = var.region

  # Credentials come ONLY from the operator's environment at apply; never
  # committed. Empty defaults keep `terraform validate` offline-green while
  # apply requires real values (the operator supplies them via -var / env).
  access_key = var.byteplus_access_key
  secret_key = var.byteplus_secret_key
}

provider "bytepluscc" {
  region = var.region

  access_key = var.byteplus_access_key
  secret_key = var.byteplus_secret_key
}

# Provider coverage note (see terraform/PROVIDER_COVERAGE.md):
#   MANAGED here: byteplus_vpc, byteplus_subnet, byteplus_security_group,
#     byteplus_ecs_instance, byteplus_tos_bucket (+ encryption/policy),
#     byteplus_iam_user/role/policy/attachment, byteplus_nat_gateway,
#     byteplus_eip_address, byteplus_clb.
#   NOT Terraform-managed (API/SDK adapter required):
#     - byteplus KMS asymmetric keys (K1..K4) — NO provider resource
#     - WORM retention on TOS buckets — NO dedicated resource (bucket policy
#       approach is covered; WORM is validated at deployment acceptance)
#     - audit-log export to a separate destination — NO provider resource
#   These are declared in ci/validation so the plan-validation suite fails if
#   someone later claims them Terraform-managed without an adapter.
