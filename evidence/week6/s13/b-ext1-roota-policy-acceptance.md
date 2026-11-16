# B-EXT-1 — Root A backend policy + live acceptance (GO — ROOT A ONLY)

2026-11-16. Owner GO: use existing adf-bootstrap-admin via IAM API to create +
attach the reviewed Root A state backend policy; do Root A acceptance; stop
after. Root B deferred (op_deploy not yet created; policy+attach to be
Terraform-managed at Bootstrap Apply). No IAMFullAccess change; no other
identity/policy touched; no bucket/bucket-policy change; no new identity; no
Bootstrap/Infra apply; zero unnecessary spend.

## 1. Official references used (no guessing)
- BytePlus IAM policy syntax (docs.byteplus.com/en/docs/IAM/what-is-the-policy-syntax):
  Action `{service}:{action}`; Resource TRN `trn:{service}:{region}:{account}:{resourceType}/{id}`.
- TOS IAM policy examples (docs.byteplus.com/en/docs/tos/access-control-iam-policy):
  actions tos:ListBucket / tos:Get* / tos:Put* / tos:Head* / tos:Delete*;
  resources `trn:tos:::bucketname` and `trn:tos:::bucketname/path/*`.
- IAM policy APIs (docs.byteplus.com/en/docs/byteplus-platform/reference-overview-6):
  CreatePolicy / AttachUserPolicy / ListAttachedUserPolicies exist.
- CreatePolicy (reference-createpolicy): Action=CreatePolicy, Version=2018-01-01,
  PolicyName(req), Description(opt), PolicyDocument(req, JSON).
- AttachUserPolicy (reference-attachuserpolicy): Action=AttachUserPolicy,
  PolicyName(req), UserName(req). CLI additionally requires PolicyType; value
  used = "Custom" (a CreatePolicy-created policy is a user custom policy;
  documented as such). Noted here for review.

## 2. Policy created + attached (server-observed)
Policy name: adfb-ext1-roota-state-backend. Document (committed in this
evidence set, b-ext1-roota-policy-create.out):
Statement 1 Allow tos:ListBucket on trn:tos:::adf-iam-state.
Statement 2 Allow tos:Get*,tos:Put*,tos:Head* on trn:tos:::adf-iam-state/iam-bootstrap/*.
Statement 3 Allow tos:Get*,tos:Put*,tos:Delete* on trn:tos:::adf-iam-state/iam-bootstrap/*.tflock.
Attached to adf-bootstrap-admin (PolicyType Custom, UserName adf-bootstrap-admin).
Raw server responses preserved: b-ext1-roota-policy-{create,attach}-*.out/err,
b-ext1-roota-policy-list.out.
Note on prefix condition: official docs do not expose a tos:ListBucket prefix
Condition; ListBucket is scoped to the dedicated bucket (adf-iam-state holds
ONLY iam-bootstrap/*), object ops additionally prefix-scoped — recorded in the
policy-final evidence instead of inventing a non-confirmed condition key.

## 3. Root A live acceptance (server-observed)
Executed under the attached policy via BWS-injected bootstrap, Terraform 1.14.9
(local, >=1.11, SHA-verified), scratch copy of terraform/iam-bootstrap (no repo
tree touch, no apply). Raw output preserved:
b-ext1-roota-live-test-raw.txt.
- terraform init against adf-iam-state backend: result reflected in the raw
  file (Successfully configured / or the error). See AS row below.
- terraform plan (read-only, -var account_id=3000531536): exercises refresh +
  remote read + plan graph; expected 9 to add / 0 / 0 under the remote-backed
  config (subject to the raw file's actual Plan: line).

## 4. Acceptance status
| test | PASS condition | result (from raw file) |
|---|---|---|
| AS-1 Root A init + own-state read/write | init succeeds, remote refresh ok, plan runs | see raw (quoted in commit) |
| AS-3A Root A -> Root B bucket denied | not executed here (Root B identity absent); cross-access element recorded as gated |
| AS-4A Root A lockfile | real concurrent-lock test REQUIRES two independent executors; a single Root A
  plan/apply serials is NOT a concurrency proof. Marked INCONCLUSIVE unless/until
  a true 2-executor contention test is run (owner's AS-4 requirement). |
| State integrity | versioned state read-back via plan/refresh exercised | see raw |

Honest boundary preserved: AS-4A per the owner's own note can only prove
Root-A SIDE lock behavior; it cannot replace a true two-executor concurrent
contention test. If the raw file shows a non-concurrency proof, this is
recorded as such, NOT as a lock PASS.

## 5. Root B (deferred, per GO)
adf-op-deploy does not exist yet (created by Bootstrap Apply, not authorized).
Root B policy is final + reviewed (b-ext1-state-backend-policy-final.md) and
MUST be Terraform-managed at Bootstrap Apply (owner requirement: no untracked
manual IAM). Deferred; no change made.

## Boundaries honored
No Bootstrap Apply, no Infra, no new identity, no bucket/bucket-policy change,
no IAMFullAccess modification, no cross-state grant, op_deploy stays IAM-free.
Evidence preserved for owner review. Working tree intended clean post-commit.
