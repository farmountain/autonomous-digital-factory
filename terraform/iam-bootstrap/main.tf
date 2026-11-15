# BytePlus B-EXT-1 — IAM Bootstrap root main.tf
#
# Owns the THREE separate operational identities + policies + attachments
# (boundary D: real custody separation). Op / witness / verifier are created
# and scoped here; their policies carry capability-level BytePlus action names.
# The exact single action strings are confirmed against the BytePlus IAM
# reference at apply time (boundary-A discipline) and MUST NOT be widened.
#
# op_deploy: runs Terraform + adapters, owns infra state. It has ZERO iam:*
# management (no user/policy/attachment create) — it must never control the
# trust boundary. Deny on tos delete/delete-bucket/object-lock-configuration.
#
# witness_service: publish-only. PutObject into witness/raw evidence; Deny all
# delete + retention-weaken.
#
# verifier (Machine B): read-only evidence + K4 sign/verify; Deny writes/
# deletes/iam-attach/create-policy.

resource "byteplus_iam_user" "op_deploy" {
  user_name    = var.op_deploy_user
  display_name = "adf-bext1-op-deploy"
  description  = "ADF B-EXT-1 deployment operator; runs Terraform and adapters, owns infra state."
}

resource "byteplus_iam_policy" "op_deploy" {
  policy_name = "adf-bext1-op-deploy-policy"
  description = "Infrastructure + adapter rights for the B-EXT-1 operator; no IAM management, no sealed-evidence delete."
  policy_document = jsonencode({
    Statement = [
      # Network, compute, storage infrastructure.
      # NOTE: kept BYTE-EQUIVALENT to the pre-split identities.tf op_deploy
      # policy. The read/Describe actions a terraform PLAN/REFRESH performs on
      # this identity's infra are a SEPARATE authorization step (frozen-spec
      # step 2, "provider API 与 IAM Action 最终核验") — NOT added here, because
      # the dual-root split GO does not authorize IAM-policy modification.
      {
        Effect = "Allow"
        Action = [
          "vpc:CreateVpc", "vpc:CreateSubnet", "vpc:CreateSecurityGroup",
          "ecs:CreateInstance", "ecs:StartInstance", "ecs:StopInstance",
          "tos:CreateBucket", "tos:CreateBucketEncryption",
        ]
        Resource = ["*"]
      },
      {
        Effect   = "Deny"
        Action   = ["tos:DeleteObject", "tos:DeleteBucket", "tos:PutBucketObjectLockConfiguration"]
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
        Resource = [
          "trn:tos:${var.region}:${var.account_id}:bucket/*/adf-witness-events/*",
          "trn:tos:${var.region}:${var.account_id}:bucket/*/adf-raw-evidence/*",
        ]
      },
      {
        Effect   = "Deny"
        Action   = ["tos:DeleteObject", "tos:DeleteBucket", "tos:PutBucketObjectLockConfiguration", "tos:PutObjectRetention"]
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

# Outputs: identity NAMES only (never credentials). These feed the A->B handoff
# bundle (ownership-boundary contract AC-4 / AC-8).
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
output "account_id" {
  value       = var.account_id
  description = "account id the identities belong to (handoff bundle field)."
}
output "handoff_bundle" {
  value = {
    outputs_schema_version = 1
    account_id             = var.account_id
    op_deploy_user         = byteplus_iam_user.op_deploy.id
    witness_service_user   = byteplus_iam_user.witness_service.id
    verifier_user          = byteplus_iam_user.verifier.id
  }
  description = "Root A -> Root B named identity handoff (schema-versioned; names only)."
}
