# B-EXT-1 — Backend Readiness attempt: config fixed, LIVE INIT BLOCKED by bootstrap lacking TOS access

2026-11-16. Part of the Backend Readiness GO (owner "1. yes, 2. yes"). Two
independent, in-scope pieces. Reported honestly: config work done, but the
LIVE backend init is BLOCKED because adf-bootstrap-admin has no TOS access on
the state buckets — exactly the access-identity decision the plan flagged.

## A. Config work (DONE, validated offline)
1. required_version raised BOTH roots: ">= 1.5.0, < 2.0.0" -> ">= 1.11.0, < 2.0.0".
2. Added a real `backend "s3"` block to BOTH roots:
   - Root A (iam-bootstrap): bucket=adf-iam-state, key=iam-bootstrap/terraform.tfstate
   - Root B (infrastructure): bucket=adf-tf-state, key=infrastructure/terraform.tfstate
   - both: region ap-southeast-1, endpoint tos-s3-ap-southeast-1.bytepluses.com,
     use_lockfile=true (native TF >=1.11 locking), force_path_style=true,
     encryption=true, skip credential/region/account validations for the
     S3-compatible non-AWS endpoint.
3. Applied Terraform's own deprecation fix: `endpoint = "..."` ->
   `endpoint { s3 = "..." }` (the previous form was deprecated and would surface
   a warning every init; removed the warning).
4. Offline validation (scratch copy, -backend=false): `terraform validate`
   -> "Success! The configuration is valid." for BOTH roots, Terraform
   1.14.9 (>=1.11, SHA-verified from HashiCorp).
5. NO IAM changed, NO resource created, NO apply, zero spend.

## B. LIVE init attempt (the blocked bit)
Ran `terraform init` on each root in a scratch copy (NOT the repo tree), under
the BWS-injected adf-bootstrap-admin, mapping TF_VAR_byteplus_* to AWS_*
for the S3 backend. Result, both roots (server-observed, deterministic):
```
Error: Failed to get existing workspaces: Unable to list objects in S3 bucket
  "<adf-iam-state|adf-tf-state>" with prefix "env:/": ... StatusCode: 403,
  api error InvalidPathAccess: Forbidden path to access server.
```
(iam-bootstrap: RequestID 257e07fae5575f52...; infrastructure: RequestID
452207fae558b9cb...; region ap-southeast-1.)

THIS IS THE ACTUAL BLOCKER. Root A executes under adf-bootstrap-admin, whose
verified policy attachments are IAMFullAccess(iam:*), AccessKeySelfManage(iAM),
NetworkAdministrator — NONE include tos object access on adf-iam-state (nor
does bootstrap have any tos:*). Terraform's s3 backend needs ListObjectsV2 +
GetObject/PutObject/etc on the state bucket to init and use it. bootstrap is
therefore structurally unable to act as Root A's backend executor as-is.

## Decision point for the OWNER (not for Hermes to assume)
The plan already required a SEPARATE backend access identity/policy per state
bucket ("do not turn bootstrap into a general TOS manager"). Two coherent
resolutions, each a distinct IAM-authorization event:
1. Root A: give adf-bootstrap-admin a SCOPED policy limited to the exact
   adf-iam-state bucket objects the backend needs (ListBucket on bucket +
   GetObject/PutObject/DeleteObject + lock on key "iam-bootstrap/*"), NOT a
   general tos grant. Root B under op_deploy: a parallel scoped policy on
   adf-tf-state. (Plan-A-style, but now on the STATE bucket after creation,
   scoped to object-level ops the backend genuinely needs — distinct from the
   rejected bucket-CREATE grant.)
2. OR a dedicated "state-backend" executor identity per root with that scoped
   policy, used only for backend init/plan, keeping bootstrap fully off TOS.

Either is a separate authorization + policy change. Hermes will NOT widen
bootstrap, will NOT create IAM, will NOT run apply, WITHOUT that event.

## Status vs Backend Readiness acceptance
| AS | status |
|---|---|
| AS-1 distinct remote backend per root, distinct keys | config DONE; live bind NOT proven (blocked) |
| AS-2 bootstrap init backend / op_deploy cannot read A | NOT TESTED (blocked on access identity) |
| AS-3 locking/encryption/versioning evidenced | use_lockfile configured; REAL concurrency test NOT yet run |
| AS-4 recovery + abnormal-exit independent per root | DESIGN only |
| AS-5 no IAM modified; plan 9/0/0; nothing applied | IAM not modified; plan re-check NOT run (blocked) |

CONCLUSION: Backend Readiness NOT passed. Blocker is the backend access-identity
decision. Owner decides between scoped-grant-on-bootstrap vs dedicated state
identity; that is the next authorization event. Not a weakening of acceptance
criteria — an honest INCONCLUSIVE/NOT TESTED that must clear before readiness.
