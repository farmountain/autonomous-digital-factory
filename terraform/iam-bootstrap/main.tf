# BytePlus B-EXT-1 — IAM Bootstrap root main.tf
#
# Owns the THREE separate operational identities + their policies/attachments
# (boundary D: real custody separation), PLUS the Root B state-backend policy
# and its attachment to op_deploy. Op / witness / verifier are created and
# scoped here; their policies carry capability-level BytePlus action names.
# The exact single action strings are confirmed against the BytePlus IAM
# reference at apply time (boundary-A discipline) and MUST NOT be widened.
#
# op_deploy: runs Terraform + adapters, owns infra state. It has ZERO iam:*
# management (no user/policy/attachment create) — it must never control the
# trust boundary. Deny on tos delete/delete-bucket/object-lock-configuration.
# Its second, separate policy is the Root B state-backend grant below.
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

# Root B state backend policy (adf-tf-state) — attached to op_deploy.
#
# Declared HERE (Root A) because op_deploy is created by this root; managing the
# policy + attachment in Terraform is what keeps Root B free of untracked manual
# IAM (owner requirement). Document matches the finalized, reviewed Root B policy
# in evidence/week6/s13/b-ext1-state-backend-policy-final.md verbatim.
#
# Scope: adf-tf-state only, its infrastructure/ prefix only, Delete only on the
# .tflock lockfile. No bucket create/delete/policy action (so it cannot create
# or weaken the bucket or object-lock/retention), no iam:* of any kind —
# op_deploy stays IAM-administration-free. ListBucket stays bucket-scoped
# because BytePlus exposes no confirmed TOS prefix condition key; each state
# bucket is dedicated to exactly one root, so listing it exposes no other
# root's state.
resource "byteplus_iam_policy" "op_deploy_state_backend" {
  policy_name = "adfb-ext1-rootb-state-backend"
  description = "Root B (infrastructure) Terraform state backend: adf-tf-state infrastructure/ prefix only."
  policy_document = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["tos:ListBucket"]
        Resource = ["trn:tos:::adf-tf-state"]
      },
      {
        Effect   = "Allow"
        Action   = ["tos:Get*", "tos:Put*", "tos:Head*"]
        Resource = ["trn:tos:::adf-tf-state/infrastructure/*"]
      },
      {
        Effect   = "Allow"
        Action   = ["tos:Get*", "tos:Put*", "tos:Delete*"]
        Resource = ["trn:tos:::adf-tf-state/infrastructure/*.tflock"]
      },
    ]
  })
}

resource "byteplus_iam_user_policy_attachment" "op_deploy_state_backend" {
  user_name   = byteplus_iam_user.op_deploy.id
  policy_name = byteplus_iam_policy.op_deploy_state_backend.id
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
