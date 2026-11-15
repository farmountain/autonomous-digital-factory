# B-EXT-1 — Bootstrap Apply PREFLIGHT (resource-by-resource approval manifest)

2026-11-14. READ-ONLY preflight for step 4 (Bootstrap Apply). NO apply, NO IAM
modification, NO credential creation, NO infra plan, NO spend. Source of truth:
the COMMITTED terraform/iam-bootstrap/main.tf at HEAD c02c5ed (working tree
matches commit for this file — verified git diff shows no change).

## Baseline correspondence
- Frozen contract: 331f4d6. Provider IAM mapping: 4a9ac22.
- Bootstrap live plan: c02c5ed (9 to add, 0 change, 0 destroy, 0 AccessDenied).
- Current HEAD: c02c5ed. terraform/iam-bootstrap/main.tf at HEAD == working tree
  (git diff HEAD -- that file is empty -> matches commit).

## 1. Exact 9 resource addresses (Plan-verified)
  byteplus_iam_user.op_deploy
  byteplus_iam_user.witness_service
  byteplus_iam_user.verifier
  byteplus_iam_policy.op_deploy
  byteplus_iam_policy.witness_publish_only
  byteplus_iam_policy.verifier
  byteplus_iam_user_policy_attachment.op_deploy
  byteplus_iam_user_policy_attachment.witness_service
  byteplus_iam_user_policy_attachment.verifier

## 2. User / policy / attachment relationships (source-verified)
  op_deploy     <- attachment.op_deploy      user=op_deploy      policy=op_deploy      Custom
  witness_svc   <- attachment.witness_service user=witness_service policy=witness_publish_only Custom
  verifier      <- attachment.verifier      user=verifier       policy=verifier       Custom

## 3. Complete policy documents (ALL statements, no conditions)
op_deploy (adf-bext1-op-deploy-policy):
  ALLOW:  vpc:CreateVpc, vpc:CreateSubnet, vpc:CreateSecurityGroup,
          ecs:CreateInstance, ecs:StartInstance, ecs:StopInstance,
          tos:CreateBucket, tos:CreateBucketEncryption   [Resource *]
  DENY:   tos:DeleteObject, tos:DeleteBucket, tos:PutBucketObjectLockConfiguration [*]
  iam actions: NONE (zero IAM management)
  read/Describe actions: NONE (deferred to infra stage step 5 — NOT added here)

witness_publish_only:
  ALLOW:  tos:PutObject
          [trn:tos:<region>:<acct>:bucket/*/adf-witness-events/*,
           trn:tos:<region>:<acct>:bucket/*/adf-raw-evidence/*]
  DENY:   tos:DeleteObject, tos:DeleteBucket, tos:PutBucketObjectLockConfiguration,
          tos:PutObjectRetention                          [*]
  iam actions: NONE

verifier:
  ALLOW:  tos:GetObject, tos:ListObjects
          [trn:tos:<region>:<acct>:bucket/*]
  ALLOW:  kms:AsymmetricSign, kms:AsymmetricVerify
          [trn:kms:<region>:<acct>:keys/adf-k4-verifier*]
  DENY:   tos:PutObject, tos:DeleteObject, tos:DeleteBucket,
          kms:ScheduleKeyDeletion,
          iam:AttachUserPolicy, iam:CreatePolicy          [*]
  NOTE: iam:AttachUserPolicy / iam:CreatePolicy appear ONLY inside the DENY
        statement — explicitly revoked, not granted.

## 4. No unintended credentials / login / access keys
  Resource types declared: byteplus_iam_user, byteplus_iam_policy,
  byteplus_iam_user_policy_attachment ONLY. No byteplus_iam_access_key, no
  login_profile, no CreateAccessKey, no access_key_id resource anywhere.
  (byteplus_secret_key VARIABLE exists only as the provider credential default
  in variables.tf — not a resource; no credentials are created by this root.)

## 5. op_deploy has ZERO IAM management
  op_deploy policy contains NO iam:* and NO iam:Create*/Attach*/Detach*/Delete*/
  Put*/Update*. (source-verified; also covered by tests/test_tf_owner_split.py
  AC-2.)

## 6. witness / verifier match frozen contract
  witness = publish-only (tos:PutObject scoped to witness+raw evidence paths)
            + Deny all delete/retention-weaken — matches 331f4d6.
  verifier = read-only evidence (tos:GetObject/ListObjects) + K4 sign/verify
             (kms:AsymmetricSign/Verify on adf-k4-verifier*) + Deny writes/
             deletes/kms ScheduleKeyDeletion/iam-attach/create-policy — matches
             331f4d6.

## 7. Plan artifact == current commit/config
  Plan ran on a scratch copy of terraform/iam-bootstrap/ (HEAD c02c5ed) with
  account_id=3000531536; no working-tree drift on main.tf. Same config planned
  at the same commit. (AccessDenied check: plan_rc=0, no Error.)

## 8. No unexpected state/backend changes
  Plan created NO tfstate (verified "no tfstate files created"). Boot root has
  NO backend block -> local default state only; nothing applied. Provider
  plugins are the pinned lock versions (byteplus 0.0.25 + bytepluscc 0.0.1).

## Verdict
  Preflight COMPLETE, all 8 items clean. Step 4 (Bootstrap Apply) remains
  NOT AUTHORIZED until the owner issues an explicit GO. This manifest does not
  create anything. Items deliberately NOT included (per contract step 2):
  op_deploy read/Describe set is a separate infra-stage authorization; bootstrap
  supplements nothing.
