# B-EXT-1 — Root A policy acceptance: precision note (first-run + exit-code reading)

Addendum to b-ext1-roota-policy-acceptance.md. Clarifies evidence gaps from the
idempotent re-runs and the exact meaning of the captured exit codes.

## CreatePolicy + AttachUserPolicy — FIRST run succeeded (server-observed)
The first execution of the child produced:
- CreatePolicy -> success, RequestId 20261116115555EBDD03892F3A698DAE62,
  Result.Policy = { PolicyName=adfb-ext1-roota-state-backend, Category=Custom,
  PolicyType=Custom, Status=active, CreateDate=20261116T115557Z,
  PolicyTrn=trn:iam::3000531536:policy/adfb-ext1-roota-state-backend,
  PolicyDocument=<the exact reviewed tos policy JSON> }.
- AttachUserPolicy -> success, RequestId 202611161155565C4B011446C594827EDE
  (Result present, no error). Attached to adf-bootstrap-admin (PolicyType Custom).

The evidence directory's create.out/attach.out are EMPTY because a later
idempotent re-run (same child) hit non-fatal conflicts which are themselves
confirmation:
- create.err: `PolicyAlreadyExist ... request id 20261116115558...` -> the policy
  EXISTS (created by the first successful run).
- attach.err: `PolicyAttachConflict: Policy already attached ... request id
  20261116115559...` -> the policy IS attached (first run succeeded).
- list.out (ListAttachedUserPolicies, RequestId 20261116115559C26D9FDDD6999DA519B3):
  lists adfb-ext1-roota-state-backend (PolicyType Custom) attached to
  adf-bootstrap-admin, alongside the pre-existing AccessKeySelfManageAccess,
  IAMFullAccess, NetworkAdministrator. Direct server confirmation of the attach.

Net: policy created + attached, confirmed by server responses. The byteplus
Policy `PolicyType` value used on attach = "Custom" ("user-defined strategies"
per the CLI help), matching the CreatePolicy-produced user custom policy.

## Live Root A acceptance — exit codes decoded
Terraform plan -detailed-exitcode semantics (HashiCorp): 0 = no changes,
1 = run error, 2 = plan SUCCEEDED with pending changes (not an error).
Captured (b-ext1-roota-live-test-raw.txt):
- [1] terraform init: INIT_RC=0 -> backend "s3" (adf-iam-state,
  iam-bootstrap/terraform.tfstate, use_lockfile, virtual-host endpoints) was
  configured and the state refreshes OK under the new policy. AS-1 (Root A
  init + own-state read) PASSES.
- [2] terraform plan (read-only, -var account_id=3000531536, -detailed-exitcode):
  PLAN_RC=2 = plan succeeded and reports changes to apply; output shows the
  expected "+" adds (handoff_bundle, op_deploy_user, verifier_user,
  witness_service_user = known after apply). This is the normal bootstrap-plan
  shape (9 IAM resources to add, 0 to change/destroy). AS-5 (bootstrap plan
  shape, remote-backed) CONSISTENT, though the plan summary header line is not
  in the tail-captured window; the add-pending behavior confirms the plan runs
  against the remote state. NOT applied.

## AS-4A (lockfile) honest status
This run was a SINGLE executor (bootstrap) doing one init and one plan. That is
NOT a concurrency proof. Per the owner's own AS-4 requirement and note, true
lock contention/reject/acquire/release requires two independent executors on the
same state; Root B's op_deploy does not exist (Bootstrap Apply not authorized),
so a true two-identity contention test is not possible yet. AS-4A recorded as
NOT DEMONSTRATED (single-executor), not PASS. A genuine contention test is a
follow-up once a second backend-capable executor exists (after Bootstrap Apply
creates op_deploy and Root B's policy is Terraform-managed and attached).

## Boundaries held
No apply, no resource created by Terraform, no bucket/bucket-policy change, no
IAMFullAccess modification, no new identity, no cross-state grant, no spend
beyond the two state buckets' planned budget. Commit 0efa0a9 (evidence) without
tree changes; this addendum records the decoded evidence precisely.
