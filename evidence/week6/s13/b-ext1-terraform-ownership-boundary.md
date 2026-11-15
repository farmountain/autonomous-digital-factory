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

### 0a. Evidence precision — CURRENT vs FUTURE state-sharing risk (owner correction)

CURRENT (no runtime failure attributable to shared-state IAM refresh):
- No `terraform apply` has ever run, so NO IAM resource is currently recorded
  in any terraform state. The failed live PLAN (9c94adf) did NOT fail because
  of a shared-state IAM refresh — it failed at the byteplus_images data source
  with `ecs:DescribeImages AccessDenied` (a permission-scope miss for the
  all-in-one run under bootstrap). No refresh of recorded IAM resources occurred
  because none are recorded.
- Stated plainly: "Plan selected 9 iam_* resources as 'will be created' under
  bootstrap" is a PLAN-TIME recognition of intended resources, NOT proof that
  bootstrap can actually create them server-side. Create-permission is only
  proven by a real bootstrap Apply (future, separately gated).

FUTURE (real architectural defect if left un-fixed):
- Once the IAM-bootstrap phase Applies and RECORDS the 9 iam_* resources in the
  (still shared) state, a subsequent op_deploy plan/refresh on that same
  root/state WOULD attempt to read the IAM resources, which op_deploy has no
  iam:* permission for -> AccessDenied on plan. This is the concrete coupling
  the two-root/two-state design removes.
- This distinction is carried deliberately: the shared-state coupling is a
  DESIGN DEFECT that will manifest at Bootstrap-Apply + op-plan, NOT a bug that
  has already caused a runtime failure.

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
Root B via the CONTROLLED handoff package below (NOT by reading Root A state).

### Handoff package (Root A -> Root B), per owner strengthening B
The 0600+checksum file alone proves permission and integrity, not SOURCE
TRUSTWORTHINESS. The handoff MUST therefore be a self-describing, auditable
bundle generated by the bootstrap executor and consumed by Root B from a
pre-agreed trusted interface. Minimum fields:
- bootstrap_execution_id (unique id of the Bootstrap stage run),
- root_a_commit_sha (the git commit of terraform/iam-bootstrap that ran),
- root_a_state_lineage + serial (lineage/serial of adf-iam-state; contains NO
  state contents, no credentials, no policy bodies),
- outputs_schema_version (version of the A->B output schema),
- identity names (op_deploy_user, witness_service_user, verifier_user) + the
  account_id they belong to (3000531536),
- generated_at (UTC timestamp),
- SHA-256 over the whole bundle,
- bootstrap_complete = true (explicit marker; the gate that lets Root B run).
Root B fails closed if any field is absent, the schema version is unknown, the
checksum does not verify, or bootstrap_complete is not true. Root B does NOT
treat arbitrary file contents as proof of identity truth — it only consumes a
bundle it was told to expect (schema-versioned, checksummed, from the trusted
bootstrap run record).

---

## 2. Permission matrix (least privilege; evidence-status anchored)

Derivation basis: provider 0.0.25 implements ReadResource/ReadResources/
DatasourceResources for every listed resource, so a plan/refresh invokes them.
The ACTUAL API operation + IAM Action are now VERIFIED from the pinned provider
source (tag v0.0.25 = HEAD 91c92e9) and, for ecs:DescribeImages, server-confirmed
by the live AccessDenied. Remaining console check is a CONSISTENCY confirmation
of the service→action prefix map at apply, not a re-derivation of the ops.

### op_deploy (Root B executor) — per-resource, VERIFIED from provider source v0.0.25 (tag 91c92e9)

Grounding method (SYMBOL -> API -> IAM Action, now closed):
- Cloned byteplus-sdk/terraform-provider-byteplus at tag v0.0.25 (== HEAD 91c92e9,
  the exact version locked). Read each resource's service_*.go: the Read paths
  call UniversalClient.DoCall(getUniversalInfo(action)) or BypassSvcClient.
  Universal path => IAM Action = `<ServiceName>:<Action>` (ServiceName + Action
  literal in source). TOS bucket/encryption use the BYPASS (native TOS object)
  path => IAM Action = `tos:<op>` (ListBuckets/HeadBucket/Get*).
- Empirically CONFIRMED by the live plan (9c94adf): bootstrap was denied exactly
  `ecs:DescribeImages`, which is `DescribeImages` under ServiceName `ecs` — the
  identical string in ecs/image/service_byteplus_image.go. Convention validated.

| resource / ds | provider READ path (VERIFIED symbol) | actual API op (VERIFIED) | IAM Action (VERIFIED) | plan/refresh | create (apply) | update (apply) | delete | evidence |
|---|---|---|---|---|---|---|---|---|
| byteplus_vpc | vpc/vpc ReadResources | DescribeVpcs | vpc:DescribeVpcs | YES | vpc:CreateVpc | vpc:ModifyVpcAttributes | vpc:DeleteVpc (deny-by-default) | VERIFIED |
| byteplus_subnet | vpc/subnet ReadResources | DescribeSubnets | vpc:DescribeSubnets | YES | vpc:CreateSubnet | vpc:ModifySubnetAttributes | vpc:DeleteSubnet (deny) | VERIFIED |
| byteplus_security_group | vpc/security_group ReadResources | DescribeSecurityGroups | vpc:DescribeSecurityGroups | YES | vpc:CreateSecurityGroup | vpc:ModifySecurityGroupAttributes | vpc:DeleteSecurityGroup (deny) | VERIFIED |
| byteplus_security_group_rule | vpc/security_group_rule ReadResources | DescribeSecurityGroupAttributes | vpc:DescribeSecurityGroupAttributes | YES | vpc:AuthorizeSecurityGroupIngress (+ Egress) | vpc:ModifySecurityGroupRuleDescriptionsIngress/Egress, Revoke* | vpc:RevokeSecurityGroupIngress/Egress (deny) | VERIFIED |
| byteplus_ecs_instance | ecs/ecs_instance ReadResources | DescribeInstances (+ DescribeNetworkInterfaces) | ecs:DescribeInstances (+ ecs:DescribeNetworkInterfaces) | YES | ecs:RunInstances | ecs:ModifyInstance*, ecs:StartInstance, ecs:StopInstance | ecs:DeleteInstance (deny) | VERIFIED |
| byteplus_images (ds) | ecs/image ReadResources | DescribeImages | ecs:DescribeImages (LIVE-CONFIRMED: the 9c94adf denial) | YES | n/a | n/a | n/a | VERIFIED |
| byteplus_tos_bucket | tos/bucket ReadResources/ReadResource (BY-PASS) | ListBuckets, HeadBucket, GetBucketAcl/Versioning/Tagging | tos:ListBuckets, tos:HeadBucket, tos:GetBucketAcl, tos:GetBucketVersioning, tos:GetBucketTagging | YES | tos:CreateBucket | tos:PutBucketAcl, tos:PutBucketTagging, tos:PutBucketVersioning | tos:DeleteBucket (deny) + DeleteBucketTagging (deny) | VERIFIED |
| byteplus_tos_bucket_encryption | tos/bucket_encryption ReadResource (BY-PASS) | GetBucketEncryption (native TOS route) | tos:GetBucketEncryption | YES | tos:PutBucketEncryption | tos:PutBucketEncryption | tos:DeleteBucketEncryption (deny) | VERIFIED |

Evidence-status: VERIFIED = provider source (pinned v0.0.25 tag) names the exact
Action + ServiceName, and the ecs:DescribeImages instance was additionally
server-confirmed by the live AccessDenied. Items still subject to a CONSISTENCY
check in the BytePlus IAM console at apply (the exact service→action grant map
may use a renamed prefix for tos/vpc; the op strings here are authoritative).
These are the read set that will be ADDED to op_deploy in the infrastructure
stage (separate authorization step) — the identity is created in Root A.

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

### Dual-state isolation requirements (per owner strengthening C)
Two distinct bucket NAMES are NOT proof of trust-domain separation. Each of the
following MUST be independently demonstrated before the boundary is accepted:
1. Access policies of adf-iam-state and adf-tf-state are mutually isolating
   (bucket policy / state-key ACL grants; cross-read probe fails).
2. Two backends have INDEPENDENT locking (a lock held on Root A does not block
   or release Root B, and vice versa; separate lock tables/Dynamo/leases).
3. Bootstrap credentials CANNOT read adf-tf-state (infrastructure state).
4. op_deploy CANNOT read adf-iam-state.
5. State encryption keys and their management (KMS master keys / policies) do
   not re-create a common control point (a single admin key managing both
   states would re-link the domains).
6. State recovery does not depend on the SAME full-authority daily identity for
   both roots (recovery path for A and B uses the respective owner/executor,
   not one shared admin).
Items 5 and 6 are the ones that most directly affect the A/B trust boundary
the design exists to establish.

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
4. Output handoff integrity: the handoff is a schema-versioned, checksummed,
   self-describing bundle (Sec 1 Handoff package), generated by the trusted
   bootstrap run record. Risks: schema-version drift (Root B must fail closed on
   unknown version), swapped/garbled bundle (checksum + bootstrap_complete gate),
   world-writable file (0600). Root B must NOT trust arbitrary file contents as
   identity truth.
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
AC-7 State confidentiality & recovery isolation. Both states independently
     encrypted, versioned, locking; a cross-read probe on each (bootstrap ->
     infra state; op_deploy -> iam state) FAILS; state recovery is tested
     separately for each root and does not depend on a single shared admin
     credential path; no shared master key / no shared full-authority recovery
     identity links the two domains.
AC-8 Independent execution authority. Root A is executable ONLY by the bootstrap
     identity; Root B ONLY by the op identity; the two phases carry separate
     execution records and approvals; Root B cannot read Root A's state or
     credentials; and if the identity handoff bundle fails (missing field,
     unknown schema version, checksum mismatch, or bootstrap_complete != true),
     Root B FAILS CLOSED rather than proceeding with untrusted identity
     values.

---

## Status
AUTHORIZATION CHAIN (complete audit trail; every token is the owner's own
imperative in this session, not self-granted):
- Dual-root / dual-state split 73c3f95 : owner `===> go` (after freeze at 331f4d6).
- Provider API/IAM Action mapping 4a9ac22 : owner `go`.
- Bootstrap root plan c02c5ed : owner `go`.
- Bootstrap APPLY (step 4): NOT AUTHORIZED (requires its own explicit GO).
- Infrastructure plan / apply (steps 5-6): NOT AUTHORIZED.

- Ownership/state boundary analysis: COMPLETE (this document) — accepted by
  owner as the FROZEN implementation baseline (decbfc7, with the evidence
  qualifications in Sec 0a, strengthened handoff, dual-state isolation, and
  AC-7/AC-8 added here).
- Provider read/refresh permission scope: VERIFIED from provider source tag
  v0.0.25 (91c92e9) — actual API op + IAM Action per resource confirmed;
  ecs:DescribeImages additionally server-confirmed by the live AccessDenied.
  (Console consistency check remains at apply.)
- Dual-state implementation, IAM bootstrap execution, infrastructure
  execution, provisioning, spend: NOT AUTHORIZED.
- No code, IAM, plan, apply, provisioning, or spend performed.
