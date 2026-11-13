# BytePlus B-EXT-1 — identity + permission provisioning (op / witness / verifier)
#
# Creates the THREE separate identities the authorization package requires
# (boundary D: real custody separation), plus the policies that scope each.
# The Terraform Bootstrap EXECUTOR is the dedicated IAM identity
# adf-bootstrap-admin (IAMFullAccess), whose credentials are supplied via the
# Bitwarden Secrets Manager / Hermes adf-provisioning profile. Root does not
# execute Terraform for routine deployment. adf-bootstrap-admin is a bootstrap
# identity ONLY — it is not a resource here (never created/modified/destroyed by
# this code) and its IAMFullAccess is never propagated to the run identities.
#
# NOTE (enforcement boundary): the applying credential is verified BEFORE apply
# to be adf-bootstrap-admin (not root, not a full-access user). Terraform itself
# cannot assert the caller's IAM identity; that is a console-side check.
#
# Policy-document format (verified): {"Statement":[{"Effect","Action","Resource"}]}
# as shown in the official byteplus_iam_policy provider example.
#
# ACTION-STRING NOTE (boundary A): these policies use capability-level BytePlus
# action names (`tos:...`, `ecs:...`, `iam:...`). The exact single strings must
# be confirmed against the BytePlus IAM action reference in the console at
# apply time and corrected there if they differ; the SCOPES and DENIES here are
# the authoritative intent and must not be widened at provisioning.

# ---------------------------------------------------------------------------
# Identity 1 — op/deploy : runs Terraform + adapters, owns state, full infra
# ---------------------------------------------------------------------------
resource "byteplus_iam_user" "op_deploy" {
  user_name    = var.op_deploy_user
  display_name = "adf-bext1-op-deploy"
  description  = "ADF B-EXT-1 deployment operator; runs Terraform and adapters, owns state backend."
}

resource "byteplus_iam_policy" "op_deploy" {
  policy_name = "adf-bext1-op-deploy-policy"
  description = "Infrastructure + adapter rights for the B-EXT-1 operator; no sealed-evidence delete."
  policy_document = jsonencode({
    Statement = [
      # Network, compute, storage infrastructure
      {
        Effect = "Allow"
        Action = ["vpc:CreateVpc", "vpc:CreateSubnet", "vpc:CreateSecurityGroup",
          "ecs:CreateInstance", "ecs:StartInstance", "ecs:StopInstance",
        "tos:CreateBucket", "tos:CreateBucketEncryption"]
        Resource = ["*"]
      },
      {
        Effect = "Deny"
        Action = ["tos:DeleteObject", "tos:DeleteBucket",
        "tos:PutBucketObjectLockConfiguration"]
        Resource = ["*"]
      },
    ]
  })
}

resource "byteplus_iam_user_policy_attachment" "op_deploy" {
  user_name   = byteplus_iam_user.op_deploy.id
  policy_name = byteplus_iam_policy.op_deploy.id
  policy_type = "Custom"
}

# ---------------------------------------------------------------------------
# Identity 2 — witness-service : publish-only (line 1) + explicit deny (line 2)
# ---------------------------------------------------------------------------
resource "byteplus_iam_user" "witness_service" {
  user_name    = var.witness_service_user
  display_name = "adf-bext1-witness-service"
  description  = "ADF B-EXT-1 witness publish-only service identity."
}

resource "byteplus_iam_policy" "witness_publish_only" {
  policy_name = "adf-bext1-witness-publish-only"
  description = "PutObject into witness/raw evidence only; deny all delete + retention weaken."
  policy_document = jsonencode({
    Statement = [
      {
        Effect = "Allow"
        Action = ["tos:PutObject"]
        Resource = ["trn:tos:${var.region}:${var.account_id}:bucket/*/adf-witness-events/*",
        "trn:tos:${var.region}:${var.account_id}:bucket/*/adf-raw-evidence/*"]
      },
      {
        Effect = "Deny"
        Action = ["tos:DeleteObject", "tos:DeleteBucket",
          "tos:PutBucketObjectLockConfiguration",
        "tos:PutObjectRetention"]
        Resource = ["*"]
      },
    ]
  })
}

resource "byteplus_iam_user_policy_attachment" "witness_service" {
  user_name   = byteplus_iam_user.witness_service.id
  policy_name = byteplus_iam_policy.witness_publish_only.id
  policy_type = "Custom"
}

# ---------------------------------------------------------------------------
# Identity 3 — verifier (Machine B) : read-only evidence + K4 anchor, no writes
# ---------------------------------------------------------------------------
resource "byteplus_iam_user" "verifier" {
  user_name    = var.verifier_user
  display_name = "adf-bext1-verifier"
  description  = "ADF B-EXT-1 independent verifier on Machine B; read-only evidence, K4 trust anchor."
}

resource "byteplus_iam_policy" "verifier" {
  policy_name = "adf-bext1-verifier-policy"
  description = "Read-only evidence + K4 sign/verify; no evidence writes or deletes."
  policy_document = jsonencode({
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["tos:GetObject", "tos:ListObjects"]
        Resource = ["trn:tos:${var.region}:${var.account_id}:bucket/*"]
      },
      {
        Effect   = "Allow"
        Action   = ["kms:AsymmetricSign", "kms:AsymmetricVerify"]
        Resource = ["trn:kms:${var.region}:${var.account_id}:keys/adf-k4-verifier*"]
      },
      {
        Effect = "Deny"
        Action = ["tos:PutObject", "tos:DeleteObject", "tos:DeleteBucket",
        "kms:ScheduleKeyDeletion", "iam:AttachUserPolicy", "iam:CreatePolicy"]
        Resource = ["*"]
      },
    ]
  })
}

resource "byteplus_iam_user_policy_attachment" "verifier" {
  user_name   = byteplus_iam_user.verifier.id
  policy_name = byteplus_iam_policy.verifier.id
  policy_type = "Custom"
}

# ---------------------------------------------------------------------------
# Outputs: identity names for the deployment tooling (never credentials)
# ---------------------------------------------------------------------------
output "op_deploy_user" {
  value       = byteplus_iam_user.op_deploy.id
  description = "op/deploy identity name."
}

output "witness_service_user" {
  value       = byteplus_iam_user.witness_service.id
  description = "publish-only witness identity name."
}

output "verifier_user" {
  value       = byteplus_iam_user.verifier.id
  description = "verifier identity name (Machine B custody)."
}
