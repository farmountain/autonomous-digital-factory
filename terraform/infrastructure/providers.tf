# BytePlus B-EXT-1 — Infrastructure root (Root B)
#
# OWNS: byteplus_vpc, byteplus_subnet, byteplus_security_group,
# byteplus_security_group_rule, byteplus_tos_bucket[*],
# byteplus_tos_bucket_encryption[*], byteplus_ecs_instance, data.byteplus_images
# — the INFRA resources only. NO IAM resources here (the 9 iam_* live in
# terraform/iam-bootstrap/ root).
#
# Execution identity: op_deploy (created by Root A / iam-bootstrap). op_deploy
# has ZERO iam:* management and NO access to root-A state. This root consumes
# the identity NAMES from root A via the controlled handoff bundle (AC-4/AC-8):
# a schema-versioned, checksummed bundle; fail-closed if any field is absent,
# the schema version is unknown, the checksum does not verify, or
# bootstrap_complete != true. It never treats arbitrary file content as proof
# of identity truth.

terraform {
  required_version = ">= 1.5.0, < 2.0.0"
  required_providers {
    byteplus = {
      source  = "byteplus-sdk/byteplus"
      version = "0.0.25"
    }
    bytepluscc = {
      source  = "byteplus-sdk/bytepluscc"
      version = "0.0.1"
    }
  }
}

provider "byteplus" {
  region = var.region
  # Credentials from the operator's environment at apply only; never committed.
  access_key = var.byteplus_access_key
  secret_key = var.byteplus_secret_key
}
provider "bytepluscc" {
  region     = var.region
  access_key = var.byteplus_access_key
  secret_key = var.byteplus_secret_key
}
