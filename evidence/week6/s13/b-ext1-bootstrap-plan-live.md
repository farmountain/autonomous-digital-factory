# B-EXT-1 — Bootstrap IAM phase independent plan (Root A) — READ-ONLY

2026-11-14. GO (user "go"): step 3 = independent read-only plan of the
iam-bootstrap root under the bootstrap executor. NO apply, NO IAM resource
creation, NO spend. Also validates the dual-root split hypothesis.

## Execution
- Identity: BWS-injected NEW adf-bootstrap-admin key (STS-verified identity,
  account 3000531536), the same verified after the old-key disable.
- Root: terraform/iam-bootstrap/ (copy in scratch under TF_DATA_DIR scratch).
- Input: account_id=3000531536 (the required no-default var); creds from BWS.
- init rc=0 (providers from pinned lock, read-only); plan rc=0.

## Result
  Plan: 9 to add, 0 to change, 0 to destroy.
  9 iam_* resources exactly:
    byteplus_iam_policy.op_deploy / .verifier / .witness_publish_only (3)
    byteplus_iam_user.op_deploy / .verifier / .witness_service           (3)
    byteplus_iam_user_policy_attachment.op_deploy / .verifier / .witness_service (3)
  NO ecs:DescribeImages AccessDenied. NO tfstate created. plan_rc=0.

## Significance (split hypothesis CONFIRMED)
- The SAME 9 iam_* resources, when run inside the old single root under
  bootstrap, were blocked by the ecs:DescribeImages AccessDenied (the all-in-one
  run mixed IAM + infra). Now isolated in Root A with NO infra data source, the
  bootstrap identity (iam:* = IAMFullAccess + self-key + network-admin) plans
  them cleanly with only iam:*. The dual-root split removes the coupling that
  caused the earlier failure.
- The read set that the infrastructure stage needs (vpc/ecs/tos Describe) is
  NOT exercised here — it belongs to Root B / op_deploy (step 5), separately.

## Boundaries
- This is a PLAN only. NO IAM resource created, NO apply, NO spend.
- op_deploy is NOT yet created (that is the bootstrap APPLY step — separate GO).
- The plan shows intended resources; it does NOT prove the bootstrap identity
  can CREATE them server-side (create-permission is proven at apply).

## Evidence
- Raw logs /tmp/boot_init.log, /tmp/boot_plan.log (session); scratch copies of
  the plan child are removed after this record.
