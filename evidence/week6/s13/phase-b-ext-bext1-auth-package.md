# B-EXT-1 Provisioning Authorization Package (AUTHORIZATION REQUEST — document only)

Status: this package is the compact authorization artifact the review process
requires BEFORE any B-EXT-1 provisioning. Producing it is the deliverable
authorized by the GO. It PROVISIONS NOTHING: no account, credential, resource,
apply, or spend. It fixes (a) account & ownership, (b) budget, (c) deployment
plan, (d) acceptance protocol, (e) failure policy, and records the four mandatory
deployment boundaries + the minimality rule.

When (and only when) the user signs this package with an explicit provisioning GO,
the plan, budget, identities and acceptance protocol herein are the contract.

2026-11-14 schema-validity status (offline, see phase-b-ext-bext1-schema-validated.md):
all six provider resource types the plan uses are present in the live byteplus
provider schema; `terraform validate` compiles clean; a negative control proves
unknown argument names are rejected. The terraform profile is therefore
SCHEMA-VALID offline. This does NOT authorize plan/apply/provisioning — those
remain separate explicit GOs.

Freeze base: 978560c (offline B-EXT-1 readiness). Referents: stage0-byteplus.md,
ext-byteplus.md, ext-aws-blueprint.md (fallback), ADF-INFRA-CONTRACT.md,
PROVIDER_COVERAGE.md, COST_RECONCILIATION.md, phase-b-ext-readiness.md.

## 0. This package does and does not authorize

Authorizes (as a document): a concrete, go/no-go provisioning plan.
Does NOT authorize: creating a BytePlus account, credentials, resources, run
`terraform apply`, spending, live execution, candidate adoption, policy change,
or autonomous learning. Those become eligible ONLY after the package is signed
by an explicit provisioning GO.

## 1. Account and ownership

- BytePlus BUSINESS account (not personal). Stage-0 risk stands: some entity/region
  types cannot self-register; a business license + org details are the realistic
  path. ELIGIBILITY MUST BE CONFIRMED at account creation (a provisioning step)
  before any resource spend; if self-service fails, the business-manager route is
  recorded, not a fallback to personal.
- Account OWNER: the ADF principal (user). Root credentials are held by the user
  and are NEVER used for routine workloads.
- Separate identities (created at provisioning, per PROVIDER_COVERAGE.md):
  - op/deploy: a named deployment operator identity (runs Terraform, owns the
    state backend) — distinct from root,
  - witness-service: dedicated service identity, publish-only,
  - verifier: independent identity for Machine B / clean admin — SEPARATE from
    the witness/operator, so it can never silently inherit producer authority
    (boundary D).
- Verifier custody: Machine B's administrator and trust-config are controlled
  independently of Machine A's operator (physical separation insufficient).

## 2. Budget (authorization ceiling, not technical enforcement)

- Monthly ceiling: SGD 50 AUTHORIZED (from the assessment). The package is honest
  that this is an authorization limit, not a guaranteed cloud billing cap.
- Recurring envelope estimate: ~SGD 21-41/month (COST_RECONCILIATION.md).
- Required before/at provisioning (will be evidenced, not assumed):
  - documented MAXIMUM-usage model and its assumptions (compute hours, storage
    volume + retention growth, KMS key-days + API calls, log ingestion, egress,
    backup/recovery copies),
  - BILLING ALERTS enabled at e.g. SGD 40 and SGD 50,
  - any available QUOTA / resource controls applied (compute hours cap, bucket
    count fixed, no auto-scaling),
  - a defined RESPONSE at ~SGD 45 and at >= SGD 50: stop/scale-down the workload,
    confirm charges that cannot be auto-stopped (minimum service fees, egress,
    data retention in WORM buckets),
  - clear statement of charges that cannot be automatically stopped: WORM retained
    storage and minimum-service charges persist while buckets exist; the stop
    procedure deletes/empties non-retained resources and quarantines WORM buckets.
- SGD 50 must be treated as the authorization ceiling, NOT as a demonstrated hard
  cap, until a real billing control is proven (boundary C).

## 3. Deployment plan (minimal B-EXT-1, five-gate-extensible)

Region: Johor, ap-southeast-1 (geographic boundary recorded: Malaysia, not
Singapore residency).

Resources to provision (from terraform/ profile, confirmed schema-valid):
- network.tf : byteplus_vpc, byteplus_subnet (ap-southeast-1a), security_group +
  HTTPS-only rules for Machine A and Machine B CIDRs.
- compute.tf : one small, low-uptime ECS witness instance from the pinned
  `adf-witness-image` (byteplus_images name_regex lookup); idle-stoppable.
- tos_buckets.tf : FIVE WORM evidence buckets (adf-raw-evidence,
  adf-witness-events, adf-sealed-results, adf-audit-logs, adf-recovery) +
  encryption. WORM retention applied by the WORM adapter (not Terraform).
- iam.tf : witness-service user + publish-only policy with explicit Deny on
  Delete/DeleteBucket/ObjectLockConfig; operator IAM separate from root.
- kms_adapter.tf : K1..K4 asymmetric keys via the KMS adapter (RSA_3072 x3 +
  EC_P384 K4). K4 key-custody separation enforced by real KMS key policy (not
  just the offline invariant).
- outputs.tf : vpc_id, sg_id, evidence bucket list, witness service user.
- state backend: SEPARATE adf-tf-state bucket (not an evidence bucket),
  versioned + encrypted + locking, restricted read/write; state credentials
  cannot modify sealed evidence (boundary B).

Key custody: K1/K2/K3 keys are operated by the service/authorization identities;
K4 verifier anchor is operated by the VERIFIER identity alone. Cross-identity
delegation that lets K1 operate K4 is denied (boundary D).

Rollback procedure: Terraform state isolation model (versioned writes, lock,
corrupted-tail recovery, see tests/test_tf_state_isolation.py). At provisioning:
  - `terraform plan` reviewed, applied under the op identity,
  - if apply fails partway, restore last-good state, delete only the partial
    non-retained resources,
  - WORM buckets (once retention is set) are NOT destroyed by rollback; they are
    quarantined and their content preserved — rollback never deletes sealed
    evidence.

## 4. Acceptance protocol (executable; offline adapters extended to real providers)

The acceptance protocol is the reviewer's itemized tests, made executable against
the DEPLOYED infrastructure (extending the offline adapter tests to real providers).
Each must produce the listed evidence; a failed or INCONCLUSIVE result = NOT PASS.

1. Restart durability — restart the witness service and the host; published WORM
   entries + witness history survive and are unchanged.
2. Concurrent publishing — >=2 concurrent publishors; no duplicate/missing/
   inconsistent sequence numbers.
3. Tampering — attempt to modify published bytes / rewrite a witness entry;
   rejected; original intact.
4. Deletion attempts — DeleteObject / force-publish / bucket deletion against a
   retained bucket; rejected (incl. privileged-deletion attempt using the deploy
   identity).
5. Audit export — export access/management logs to the SEPARATE destination;
   verify the export is complete and tamper-evident (audit adapter tamper hash);
   an ordinary admin cannot delete it.
6. State recovery — corrupt/truncate the tf state tail; the recovery procedure
   restores last-good; a concurrent second writer is excluded while locked.
7. Independent reconstruction from Machine B — a verifier on Machine B rebuilds
   the complete evidence chain WITHOUT trusting the producer's summaries; digests
   match; producer PASS is never consumed.

Each acceptance test is recorded with its exact command + raw output as evidence
(docs/evidence/reference/), the way the B-Integration probes were recorded.

## 5. Failure policy (mandatory)

- Any failed or INCONCLUSIVE trust test in section 4 => B-EXT-1 = NOT PASS.
- Acceptance criteria are NOT weakened to obtain a green result; a pass is only a
  pass when every item is independently, verifiably met (same rule as the offline
  B-Integration gate).
- A boundary failure (A: real service semantics, B: real state locking, C: budget
  not technically capped, D: custody separation) is a defect report, not a
  documentation edit.
- No green deployment result upgrades itself to operational authorization: even a
  fully passing B-EXT-1 does not authorize live execution, adoption, or policy
  change.

## 6. Boundaries that remain mandatory acceptance conditions

A. Fake-provider tests establish adapter behavior, NOT BytePlus service semantics.
   Real cloud evidence required for: KMS key metadata/algorithm/usage/protection,
   K1/K4 separation via key policies, WORM overwrite/delete/privileged-delete
   rejection, audit export to a separate destination, evidence recovery after
   service/account disruption.
B. The state-isolation model is not object-storage assurance. Real BytePlus
   storage must prove locking, concurrent-write exclusion, recovery, credential
   separation, AND state confidentiality/recovery (state may carry sensitive
   material).
C. SGD 50 is the authorization ceiling — not a demonstrated hard spend cap. Real
   billing alerts + quota + stop procedure must be proven; WORM-retained and
   minimum-service charges that cannot auto-stop are disclosed.
D. Trust domains are real custody, not logical names. Deployed identities,
   administrators, credentials and verifier must demonstrate separation; the
   verifier must not silently inherit the producer's authority.

## 7. Minimality (mandatory architecture rule)

B-EXT-1 stays a MINIMAL witness-and-evidence service. Its interfaces are
provider-neutral (contract) so they do not constrain B-EXT-2..5. No B-EXT-2..5
resource is provisioned in B-EXT-1. Five-gate expansion is a future capability,
NOT a reason to create those services now.

## 8. Govern-and-nothing-else

Producing this package authorized NO provisioning, no account, no credential, no
resource, no spend, no live execution, no adoption, no policy change, no
autonomous-learning claim. This package is the go/no-go contract; it is not the GO.
