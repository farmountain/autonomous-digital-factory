# BytePlus B-EXT-1 — IAM Bootstrap root (Root A)
#
# OWNS: byteplus_iam_user.{op_deploy,witness_service,verifier},
# byteplus_iam_policy.{op_deploy,op_deploy_state_backend,witness_publish_only,verifier},
# byteplus_iam_user_policy_attachment.{op_deploy,op_deploy_state_backend,
#   witness_service,verifier} — 11 iam_* resources (3 users + 4 policies +
# 4 attachments). NO infra (vpc/subnet/sg/tos/ecs) resources here.
#
# Execution identity: adf-bootstrap-admin (IAMFullAccess = iam:*, which this
# root's plan needs to CREATE the three operational identities/policies/
# attachments). Root A is a bootstrap-only executor; it must NOT carry any
# infra (ecs/vpc/tos) permission.
#
# Output interface to Root B (infrastructure): identity NAMES + account_id ONLY,
# via the controlled, schema-versioned, checksummed handoff bundle (see
# backends.md + the ownership-boundary contract AC-4/AC-8). Never credentials,
# never state contents, never policy bodies.

terraform {
  required_version = ">= 1.11.0, < 2.0.0"
  required_providers {
    byteplus = {
      source  = "byteplus-sdk/byteplus"
      version = "0.0.25"
    }
  }

  # State: adf-iam-state (Root A). Distinct key; TOS S3-compatible endpoint;
  # native lockfile (Terraform >=1.11). Credentials injected at run time.
  backend "s3" {
    bucket                      = "adf-iam-state"
    key                         = "iam-bootstrap/terraform.tfstate"
    region                      = "ap-southeast-1"
    endpoints                   = { s3 = "https://tos-s3-ap-southeast-1.bytepluses.com" }
    use_lockfile                = true
    skip_credentials_validation = true
    skip_region_validation      = true
    skip_requesting_account_id  = true
    force_path_style            = false
    encrypt                     = true
  }
}

provider "byteplus" {
  region = var.region
  # Credentials from the operator's environment at apply only; never committed.
  access_key = var.byteplus_access_key
  secret_key = var.byteplus_secret_key
}
