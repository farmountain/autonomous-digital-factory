# B-EXT-1 — Terraform Ownership & State Boundary Contract (DESIGN ONLY)

2026-11-14. Top-to-bottom: identities must be separated at the Terraform
resource-ownership AND state level, not by switching runtime credentials.
SCOPE: read-only analysis + design. NO code changes, NO IAM modification, NO
plan, NO apply, NO provisioning, NO spend. `identities.tf` / terraform roots /
state are NOT modified by this document.

Owner directive resolved first:
"Do not proceed directly to the two-stage execution. First resolve the
Terraform ownership boundary ... No code changes, no IAM modifications, no
plan, no apply, no provisioning, no spend. Return: proposed root/state
architecture, permission matrix, state access matrix, migration risks,
acceptance criteria."

---

## 0. Current-state facts (VERIFIED)

- Single terraform root: `/autonomous-digital-factory/terraform/` holds
  identities.tf (IAM) + network.tf + tos_buckets.tf + compute.tf + iam.tf +
  providers.tf + variables.tf + outputs.tf + versions.tf + *.md, one
  `.terraform.lock.hcl`.
- NO `backend "..."` block anywhere -> default LOCAL state
  (`terraform.tfstate` in the root). IAM and infrastructure currently share
  ONE root module and ONE local state file. This confirms the user's concern:
  switching credentials alone is NOT sufficient separation (op_deploy plan
  would attempt to Refresh the IAM resources recorded in the shared state).
- No state file is tracked in git (good; nothing to migrate from git history).
- Provider 0.0.25 symbols (verified from the binary): every infrastructure
  resource + data source used by the config has a Read/Refresh path
  (`ReadResource`/`ReadResources`/`DatasourceResources`) in addition to
  Create/Modify/Remove:
    - byteplus_vpc        -> byteplus/vpc/vpc     (ReadResources / Datasource)
    - byteplus_subnet     -> byteplus/vpc/subnet  (ReadResources / Datasource)
    - byteplus_security_group      -> byteplus/vpc/security_group  (Read+Datasource)
    - byteplus_security_group_rule -> byteplus/vpc/security_group_rule (Read+Datasource)
    - byteplus_ecs_instance -> byteplus/ecs/ecs_instance (ReadResources / Datasource)
    - byteplus_images (data source) -> byteplus/ecs/image (DatasourceResources)
    - byteplus_tos_bucket -> byteplus/tos/bucket (ReadResources / Datasource)
    - byteplus_tos_bucket_encryption -> byteplus/tos/bucket_encryption (ReadResource)
  => A terraform PLAN/REFRESH reads EVERY declared resource + data source, not
     only the explicable byteplus_images data source. op_deploy therefore needs
     read/Describe access to ALL of vpc, subnet, security_group(+rule), tos
     bucket(+encryption), ecs instance, images — not just ecs:DescribeImages.

---

## 1. Proposed root / state architecture

Two independent Terraform roots, two independent states, two execution
identities. NO sharing of state.

### Root A — terraform/iam-bootstrap/
  - Owner of: byteplus_iam_user.{op_deploy,witness_service,verifier},
    byteplus_iam_policy.{*}, byteplus_iam_user_policy_attachment.{*}
    (the 9 iam_* resources) + their outputs.
  - Execution identity: adf-bootstrap-admin (already has iam:* — this phase
    PROVEN in the live plan's "9 iam_* will be created").
  - State: adf-iam-state (SEPARATE bucket/myotomy; versioning + lock + SSE;
    restricted read/write to op_deploy read-only for OUTPUT consumption, or
    better: state not exposed at all — see State access matrix).
  - providers: byteplus only.
  - inputs: project, region, account_id, {op,witness,verifier}_user (or
    defaulted names).
  - outputs: op_deploy_user, witness_service_user, verifier_user (NAMES only;
    NEVER credentials).

### Root B — terraform/infrastructure/
  - Owner of: byteplus_vpc, byteplus_subnet, byteplus_security_group,
    byteplus_security_group_rule, byteplus_tos_bucket.[x5],
    byteplus_tos_bucket_encryption.[x5], byteplus_ecs_instance (the infra /
    data-source resources). NO IAM resources.
  - Execution identity: op_deploy (created by Root A). Its policy MUST grant
    the READ/Describe actions every plan performs (full matrix below), not just
    the create/start/stop currently listed.
  - State: adf-tf-state (the existing design's SEPARATE infra state bucket —
    distinct from evidence buckets). NO access to Root A state.
  - providers: byteplus only.
  - inputs: project, region, shared_egress_cidr (infra), image, vpc/subnet
    CIDRs, instance type, bucket names, and the identity NAMES from Root A
    outputs (op use: op_deploy only ever references the infra; it does NOT
    need IAM state/creds).
  - outputs: vpc_id, sg_id, evidence_buckets (for downstream tooling, not creds).

### Root C — evidence operations (witness_service / verifier)
  - NOT a Terraform root. Runtime service + verifier under their own
    identities/policies (already designed in identities.tf). No state.

Interface between A and B: Root A outputs only NAMES (user names), consumed by
Root B via an explicit inputs file or a controlled variable, NEVER by reading
Root A state directly. op_deploy must NOT be able to read/modify bootstrap
state, and must have no iam:*.

---

## 2. Permission matrix (least privilege, from provider Read/Refresh evidence)

Derivation basis: provider 0.0.25 implements ReadResource/ReadResources/
DatasourceResources for every listed resource; a terraform plan/refresh invokes
them, so each resource's read/describe action is required at PLAN time, and the
create/update/delete actions at apply.

### op_deploy (Root B executor)
| op class | required actions (plan/apply) |
|---|---|
| Plan/Refresh reads (REQUIRED — currently MISSING in op_deploy policy) | vpc:DescribeVpcs, vpc:DescribeSubnets, vpc:DescribeSecurityGroups, vpc:DescribeSecurityGroupRules (or equivalent List/Get per provider), ecs:DescribeImages, ecs:DescribeInstances (or ecs:GetInstance), tos:GetBucketEncryption / tos:GetBucketLocation / tos:HeadBucket / tos:GetBucketAcl (the reads the provider performs), tos:ListBuckets |
| Create (apply) | vpc:CreateVpc, vpc:CreateSubnet, vpc:CreateSecurityGroup, (vpc:AuthorizeSecurityGroupIngress for the SG rule), ecs:CreateInstance (+ start if applied), tos:CreateBucket, tos:CreateBucketEncryption |
| Update (apply, if drifts) | the provider's ModifyResource per resource = vpc:ModifyVpc/ModifySubnet/..., ecs:ModifyInstance*, tos:ModifyBucket* |
| Delete | NOT granted by default (reviewed separately; terraform destroy is not in the pilot's daily operation) |
| IAM management | NONE — op_deploy has no iam:* (boundary preserved) |
| Access to bootstrap state / credentials | NONE |

### adf-bootstrap-admin (Root A executor)
| op class | granted |
|---|---|
| iam:* | yes (creates the 3 identities/policies/attachments) |
| iam:CreateAccessKey/etc | via AccessKeySelfManageAccess (self-only) |
| ECS/VPC/TOS read | NOT needed — Root A has no infra resources |
| Infra create/destroy | NOT granted |

### witness_service / verifier (runtime)
- witness-service: tos:PutObject to witness/raw evidence paths + Deny
  delete/retention-weaken (existing policy).
- verifier: tos:GetObject/ListObjects + kms:AsymmetricSign/Verify on adf-k4
  + Deny writes/deletes/IAM-attach (existing policy).
- Both: NO iam management.

Exact single action strings remain "confirm at apply" (boundary-A discipline):
the capability-level names above are the scopes; the provider's exact Action
grammar must be validated against the BytePlus IAM reference at provisioning.

---

## 3. State access matrix

| State | owner (write) | read | deny |
|---|---|---|---|
| adf-iam-state (Root A) | adf-bootstrap-admin | Root B consumes NAMES via outputs ONLY (a trusted transfer, e.g. an authenticated outputs file/remote read by op_deploy scoped to the single output), or op_deploy denied entirely and names passed by the operator | op_deploy: no state read/WRITE, no iam:*; witness/verifier: none |
| adf-tf-state (Root B) | op_deploy (through its op policy) | op_deploy only; bootstrap does not read it post-bootstrap | bootstrap: not needed; witness/verifier: none |
| evidence buckets (adf-raw-*, etc.) | runtime/witness (PutObject) + Terraform Root B creates them | verifier read-only | op_deploy: Deny tos:DeleteObject/DeleteBucket/ObjectLock/Retention; bootstrap: none |
| Root A state credentials | never exposed to Root B | — | op_deploy has no credentials for Root A state |

Principle: state is per-ownership-boundary; credentials for one root's state are
never shared with the other. The ONLY channel A->B is the identity NAMES
output, delivered through a controlled, audited handoff (not by op_deploy
calling `terraform output -state=<rootA>` with bootstrap creds).

---

## 4. Migration risks

1. Shared-state copy: current single root has NO remote state (local). Risk is
   LOW because nothing was applied yet (no resources exist). If a local
   terraform.tfstate had accumulated, it would need a clean split; it does not.
2. Provider action-string drift: adding read/Describe actions to op_deploy is
   guessed at capability level; if BytePlus's Action names differ at apply, the
   plan still fails. Mitigate by validating each action against the IAM
   reference in the console before apply (boundary A).
3. Two-root bootstrap ordering: Root A must complete BEFORE Root B can run
   (op_deploy must exist to execute Root B). Ordering + a "bootstrap complete"
   marker is required; a partially-applied Root A blocks B.
4. Output handoff integrity: Root A outputs are names only, but if the handoff
   file is world-writable or unauthenticated, an attacker could swap identity
   names. Mitigate: 0600 handoff, checksum/audit.
5. Locking across two states: two buckets need their own lock+versioning; a
   misconfigured backend (single bucket for both) re-creates the coupling. Each
   root declares its own backend with a distinct prefix/key.
6. Regression: infra Root B now references identity names from Root A outputs;
   if Root A output schema changes, Root B breaks. Version both output
   schemas.

---

## 5. Acceptance criteria (design-level; execution needs separate GO)

This document + the four records below are accepted when the OWNER reviews
them; it does NOT authorize changes. When the boundary design is OWNER-ACCEPTED,
the following become the executable contract for a subsequent GO:

AC-1 Two distinct terraform roots (iam-bootstrap/ and infrastructure/) each with
     its own backend/state key; NO single-root shared state. Verified by
     `terraform -chdir=<root> state list` showing disjoint resource sets and
     distinct `backend` keys.
AC-2 op_deploy has ZERO iam:* management permissions and NO access to
     adf-iam-state credentials; its policy carries the full read/Describe set
     from the matrix (so plan runs without AccessDenied on refresh).
AC-3 bootstrap has NO infra (vpc/subnet/sg/bucket/ecs/image) permissions and no
     infra-state access.
AC-4 A->B interface = identity NAMES only (never credentials/state); handoff is
     0600 + checksum/audited; verified by a negative probe that op_deploy
     cannot `terraform output` Root A.
AC-5 A failed or INCONCLUSIVE trust test at provisioning keeps the gate NOT
     PASS (unchanged).
AC-6 No resource/migration/spend occurred under this design; each execution
     phase is gated by its own explicit GO.

---

## Status
- Ownership/state boundary analysis: COMPLETE (this document).
- Provider read/refresh permission scope: COMPLETE (evidence from 0.0.25 symbol
  table + prior live plan).
- No code, IAM, plan, apply, provisioning, or spend performed.
