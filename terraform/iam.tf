# BytePlus B-EXT-1 — IAM (separate operational identities)
#
# The runner/operator NEVER uses root. A dedicated witness-service identity
# exists with publish-only capability. The verifier's trust config is a different
# domain (Machine B) and is NOT managed here.

resource "byteplus_iam_user" "witness_service" {
  user_name = var.witness_service_user
}

# Witness service: publish-only to adf-witness-events + write raw evidence to
# adf-raw-evidence. The deny clause is the fail-closed guard: no delete, no
# bucket-level retention/lock mutation. The exact BytePlus ARN format for TOS
# objects is confirmed at provisioning; the deny never depends on it, and the
# allow-scope is tightened with the real account id via var.account_id.
resource "byteplus_iam_policy" "publish_only_to_evidence" {
  policy_name = "adf-bext1-witness-publish-only"
  policy_document = jsonencode({
    Version = "1"
    Statement = [
      {
        Effect = "Allow"
        Action = ["tos:PutObject"]
        Resource = ["arn:tos:${var.region}:${var.account_id}:bucket/*/adf-witness-events/*",
        "arn:tos:${var.region}:${var.account_id}:bucket/*/adf-raw-evidence/*"]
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

resource "byteplus_iam_user_policy_attachment" "witness" {
  user_name   = byteplus_iam_user.witness_service.id
  policy_name = byteplus_iam_policy.publish_only_to_evidence.id
  policy_type = "Custom"
}
