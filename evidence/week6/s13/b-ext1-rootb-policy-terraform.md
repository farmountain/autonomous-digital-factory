# B-EXT-1 — Bootstrap Plan update: Root B state-backend policy now Terraform-managed

2026-11-28. Follow-up to the Root A-only acceptance (2026-11-16, commits
0efa0a9 + f3f08a8). Scope this run: declare the reviewed Root B state-backend
policy AND its attachment in the Root A Terraform root, then re-verify the
Bootstrap Plan shape OFFLINE + with a READ-ONLY live plan. NO apply, NO IAM API
write, NO bucket/bucket-policy change, NO new identity created this run.

## What changed (Terraform code, 2 resources)

terraform/iam-bootstrap/main.tf now declares:

1. `byteplus_iam_policy.op_deploy_state_backend`
   name `adfb-ext1-rootb-state-backend`; document is the finalized Root B policy
   from b-ext1-state-backend-policy-final.md verbatim:
   - Allow tos:ListBucket on trn:tos:::adf-tf-state
   - Allow tos:Get*,tos:Put*,tos:Head* on trn:tos:::adf-tf-state/infrastructure/*
   - Allow tos:Get*,tos:Put*,tos:Delete* on trn:tos:::adf-tf-state/infrastructure/*.tflock
   No bucket create/delete/policy action; no iam:*; no Condition invented;
   ListBucket bucket-scoped exactly as BytePlus documents (no confirmed prefix
   condition key exists — same honest substitution as the Root A policy).
2. `byteplus_iam_user_policy_attachment.op_deploy_state_backend`
   attaches it to `byteplus_iam_user.op_deploy` (PolicyType Custom).

Root A resources are now 11 (3 users + 4 policies + 4 attachments). Nothing
else in the trust boundary changed: op_deploy still has zero iam:*; witness and
verifier policies are byte-identical; infrastructure root still has zero IAM
resources.

## Root A policy — deliberate NOT re-declared (drift recorded)

`adfb-ext1-roota-state-backend` (adf-bootstrap-admin / adf-iam-state) was
created via the IAM API on 2026-11-16 under "GO ROOT A ONLY", before any
Terraform state existed. Declaring it in Terraform now would make Bootstrap
Apply attempt a duplicate CreatePolicy. It is therefore deliberately absent from
the root, with a test asserting that (`test_ac9_roota_policy_not_redeclared`).
Adopting it requires an explicit import decision by the owner (import block or
`terraform import` against the existing PolicyTrn
`trn:iam::3000531536:policy/adfb-ext1-roota-state-backend`, plus the existing
attachment); not done here because import is a state-write and was not part of
this GO.

## Verification (all commands actually run this session)

| check | command | result |
|---|---|---|
| fmt | `terraform fmt -recursive -check` (iam-bootstrap) | rc=0 |
| validate A | `terraform validate` (iam-bootstrap, provider 0.0.25) | Success! The configuration is valid. |
| validate B | `terraform validate` (infrastructure) | Success! The configuration is valid. |
| offline gate | `bash scripts/validate_terraform.sh` | ALL OFFLINE VALIDATION PASSED (dual-root) |
| targeted tests | `pytest tests/test_tf_owner_split.py -q` | 18 passed (15 pre-existing + 3 new AC-9) |
| full suite | `pytest -q` | 1122 passed |
| lint | `ruff check .` | All checks passed! |
| format | `ruff format --check .` | 384 files already formatted |
| live init (read-only) | `terraform init` in scratch copy, Terraform 1.14.9, BWS-injected bootstrap | INIT_RC=0 |
| live plan (read-only) | `terraform plan -detailed-exitcode -var account_id=3000531536` | PLAN_RC=2 = plan OK, pending changes |
| plan shape | plan.log | `Plan: 11 to add, 0 to change, 0 to destroy` |
| new resources visible | plan addresses | `byteplus_iam_policy.op_deploy_state_backend`, `byteplus_iam_user_policy_attachment.op_deploy_state_backend` both "will be created" |
| no destructive verbs | grep `must be replaced|will be destroyed|forces replacement` | 0 matches |

Raw plan log: b-ext1-rootb-policy-plan-raw.txt (292 lines, full plan output).
Tests added: AC-9 in tests/test_tf_owner_split.py — policy declared + scoped to
adf-tf-state only, no bucket/IAM actions, attachment to op_deploy only, Root A
policy not re-declared.

## Acceptance status (honest)

| item | status | why |
|---|---|---|
| Root B policy Terraform-managed (code) | PASS | declared + attached in Root A config; AC-9 tests |
| Bootstrap Plan shape includes it | PASS | live read-only plan: 11 add / 0 change / 0 destroy |
| Root A init/plan still green under its policy | PASS (re-confirmed) | INIT_RC=0, PLAN_RC=2 this run |
| AS-2 op_deploy cannot read Root A state | NOT TESTED | op_deploy does not exist until Bootstrap Apply; cross-read probe is post-apply |
| AS-3/AS-4A real 2-executor lock contention | NOT DEMONSTRATED | still needs two independent backend-capable executors after apply |
| Bootstrap Apply | NOT AUTHORIZED | zero resources created; plan only |
| Infrastructure Plan/Apply | NOT AUTHORIZED | untouched |

## Next gate (owner decision)

Bootstrap Apply is the next authorization event. If granted, the same apply
creates the 11 resources INCLUDING op_deploy and its Root B state policy +
attachment, then:
1. Root B live init/plan under op_deploy (AS-2 own-state access).
2. Cross-read probes: bootstrap -> adf-tf-state denied; op_deploy -> adf-iam-state
   denied (AS-3).
3. True two-executor lock contention test on adf-tf-state (AS-4A), now possible.
4. Root A policy adoption decision (import vs documented exception).

## Files changed

- terraform/iam-bootstrap/main.tf (policy + attachment, comments)
- terraform/iam-bootstrap/providers.tf (resource inventory comment 9 -> 11)
- terraform/iam-bootstrap/backends.md (backend-policy ownership + Root A drift)
- tests/test_tf_owner_split.py (AC-9: 3 tests)
- evidence/week6/s13/b-ext1-rootb-policy-plan-raw.txt (raw read-only plan)
- docs/evidence/11-manifest.sha256 (regenerated)

## Boundaries held

No apply. No IAM API call this run. No policy/attachment changed server-side.
No bucket/bucket-policy change. No new identity. No spend. Live interaction was
exactly one `terraform init` + one `terraform plan` in a scratch copy, both
read-only against adf-iam-state.
