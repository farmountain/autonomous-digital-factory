# Phase B — External Operational Trust Validation — AWS infrastructure blueprint

Authorization: "yes for AWS" (session 2026-11-13) — AWS was recorded as the
reference platform for the external ADF deployment. NOTE (later working-assumption
change): BytePlus is now the PRIMARY external-cloud candidate and this AWS
blueprint is retained as the FALLBACK/SECONDARY reference (see
phase-b-ext-byteplus.md). The architecture and security boundaries here remain
valid as the analogous fallback design.

This document is a CONCRETE INFRASTRUCTURE BLUEPRINT: account structure, services,
deployment topology, security boundaries, estimated monthly cost, and gate-by-gate
provisioning requirements. It provisions NOTHING. No account, role, key, bucket,
resource, credential or cost commitment is created by this document. None of this
exists yet.

Baseline: frozen offline B-Integration checkpoint 293e52e. Referent design:
evidence/week6/s13/phase-b-ext-milestone.md (B-EXT-1..5, four trust boundaries).

## 1. Account structure (three separate trust domains)

Three AWS accounts, each its own administrative trust domain under AWS
Organizations (a single AWS Organizations management account, but the three
workload accounts below are separately adminned):

  Account A — adf-control (ADF Control / Development)
  Purpose: existing development, CI (GitHub Actions), the producer/runner, and
  the offline harness. Holds NO external trust material.
  Admin: current developer identity.

  Account B — adf-external-trust (External Trust Infrastructure)
  Purpose: the externally administered witness, durable evidence store, KMS keys,
  deployment runtime, and audit logs. This is the trust domain the runner CANNOT
  rewrite.
  Admin: a SEPARATE identity/custody (distinct from Account A's admin).

  Account C — adf-verifier (Independent Verification) — or a separately
  administered environment
  Purpose: clean-clone verification, independent trust-root acquisition, evidence
  reconstruction and adversarial verification.
  Admin: a THIRD, separately administered identity/custody.

This is the proposed topology from the preceding assessment, made concrete. No
account has been created; all three are notional until B-EXT-1.

## 2. Service map (what lives where)

Account B — external-trust
- API Gateway + Lambda: the witness service endpoints (/publish, /rewrite denial,
  /shortfall, /witnessed) — a publish-only append-only witness over real HTTPS.
- DynamoDB (append-only table) or S3 Object-Lock bucket: durable, append-only
  witness storage; deny-write-after-publish enforced at the store, not by code.
- KMS (customer-managed, separate per function): provider receipt verification
  key, evidence sealing key, trust-root signing material.
- ECR: deployment-grade immutable runtime image.
- S3 (separate bucket): provider receipt + raw evidence + sealed evidence store.
- CloudTrail + CloudWatch logs: immutable audit trail of the trust account itself.
  Audit logs are written to an S3 bucket with Object Lock in ACCOUNT C (not B), so
  the trust account cannot delete its own audit trail.

Account C — verifier
- A clean-clone verification environment (e.g. an isolated EC2 or a GitHub Actions
  self-hosted runner in its own VPC) that re-derives the evidence chain WITHOUT
  trusting the producer's summaries.
- Independent trust-root pin acquisition (reads B's pinned state over a read-only
  cross-account role; holds no write capability).
- Performs adversarial verification and clean-env digest reproduction.

Account A — control
- The producer/runner AWS identity has publish-only IAM policies scoped to B's
  witness endpoint and write access to the evidence bucket with NO permission to
  modify already-published entries. It holds no delete/force/trust-root path.

## 3. Deployment topology

  [Account A runner] --publish-only HTTPS--> [Account B API GW -> Lambda -> store]
                    --raw evidence + receipt--> [Account B S3 evidence store]
  [Account C verifier] --read-only cross-account role--> [Account B audit S3][B store]
  [Account C] --clean-clone re-derive + adversarial verify--> verdict

Every cross-account access uses IAM roles (no long-lived keys). Inter-region is
us-east-1 initially. The witness, evidence store and audit trail are in DIFFERENT
trust admin domains from the runner (A vs B vs C).

## 4. Security boundaries

- Organizations SCPs: account B/C cannot be written by account A policy; A is
  denied delete/force on B's witness + audit + trust-root material.
- KMS per-function customer-managed keys; B's admin can rotate, A cannot.
- Publish-only IAM: the runner's role permits only the witness publish action and
  evidence write; no delete, no list-write, no GetObject on published tails.
- Audit immutability: B's audit logs land in ACCOUNT C's Object-Lock bucket.
- Two-person trust-root changes: enforced at the protected Git host (B-EXT-2),
  which is NOT AWS-native (see below) — the two signing identities + protected
  branch rule live at that external Git host; AWS enforces the IAM side.
- Vendor/dependency pinning: the immutable runtime image is content-addressed in
  ECR; user-site/.pth are disabled in the image.

## 5. Gate-by-gate provisioning requirements (design only)

B-EXT-1 (external witness): create Account B witness stack — API GW + Lambda +
append-only store (DynamoDB/S3 Object Lock) + KMS witness key + CloudTrail; cross-
account read-only role for C; publish-only role for A. Evidence: durability,
authentication, transport, independent verification from C. (Needs B-EXT-1 GO.)

B-EXT-2 (external protected Git + two-person auth): NOT AWS-native in the required
two-signature sense. Design uses a SEPARATELY HOSTED external Git (e.g. a dedicated
GitHub org/branch-protection with two required approvers, or a self-hosted
Gitea/GitLab in its own domain) PLUS AWS IAM-side enforcement. Two distinct signing
identities, server-side denyNonFastForwards + protected branch. Cloud/host selection
is part of THIS gate's GO, not mandated here.

B-EXT-3 (provider receipts + key provenance): KMS asymmetric key for provider
verification + receipt validation must be driven by the PROVIDER's attestation. AWS
provides the key custody and verification compute; it does NOT itself prove the
provider's identity or that the provider issued the receipt. The provider-supported
attestation (asymmetric signature tied to that provider) must be supplied by the
provider. Blueprint: provision KMS + a verifier that rejects any key other than the
validated provider key; the provider identity layer remains provider-dependency.

B-EXT-4 (immutable runtime + clean-admin verify): push the content-addressed image
to ECR in B; deploy from that image in an isolated runtime (Fargate/EC2 in a
private VPC subnet); C performs clean-admin verification. user-site/.pth/
sitecustomize disabled; maps secondary.

B-EXT-5 (DR/rotation/rehearsal): S3 versioning + cross-account replication or
Object-Lock snapshots; trust-root rotation runbook executed with two-person auth;
hosted adversarial rehearsal reproducing force-push / witness-compromise / key-loss
/ replay and each aborts fail-closed; clean-env digest reproduction after each step.

## 6. Estimated monthly cost (design estimate, NOT a commitment)

Rough on-demand, single-region, low-traffic envelope — the witness and verifier do
not need sustained compute. Figures are order-of-magnitude and will be confirmed at
provisioning time; they are NOT a quote.

  Account A (control, existing + publish-only roles) ........ ~$0-30/mo  (mostly
    existing; adds only a publish-only IAM + role, negligible).
  Account B (external-trust):
    KMS (3 customer keys, ~$1 ea) ...................... ~$3/mo
    API Gateway (low traffic ~1M calls) ................ ~$3-10/mo
    Lambda (low) ........................................ ~$0-5/mo
    DynamoDB append-only (on-demand, low) .............. ~$1-5/mo
    S3 evidence + ECR image (small) .................... ~$1-5/mo
    CloudTrail + CloudWatch (S3 landing in C) .......... ~$5-20/mo
    NAT GW (if private-subnet runtime) ................. ~$32-36/mo
    Fargate runtime instance (small, if always-on) ..... ~$15-30/mo
    Subtotal B ......................................... ~$60-110/mo
  Account C (verifier, isolated + audit sink):
    EC2 (small verifier, t3.micro/small) ............... ~$8-25/mo
    S3 audit Object Lock (small) ....................... ~$1-5/mo
    Subtotal C ......................................... ~$10-30/mo

  TOTAL ESTIMATE: ~$70-170/mo at low traffic and minimal always-on compute.
  Includes the NAT and Fargate line items only if always-on private runtime is
  used; a serverless/spawn-on-demand verifier lowers C. Real spend is confirmed
  only after B-EXT-1 provisioning and usage.

This estimate is explicitly provisional; the design does not create a budget
commitment and no cost is incurred until a gate is provisioned under its own GO.

## 7. What does NOT change

- No cloud account, AWS resource, credential, or cost commitment is created by
  this blueprint.
- External deployment still NOT AUTHORIZED until B-EXT-1 (and each gate's own GO).
- AWS is the emerging reference for the INFRASTRUCTURE layer, but B-EXT-2 (Git
  host) and B-EXT-3 (provider identity/provenance) are NOT purely AWS problems and
  their external component selection is owned by those gates' GO.
- Live planner experiments, candidate adoption, production policy modification:
  NOT AUTHORIZED. Autonomous-learning claims: NOT DEMONSTRATED.

## 8. Open decisions for the B-EXT-1 GO

Before B-EXT-1 can be provisioned, these must be settled by explicit decision (not
by this blueprint):
1. Cost authority / budget cap for the external environment.
2. The exact AWS account(s) creation path (who holds root for B/C), and the
   separate admin identities for B and C.
3. The external Git host for B-EXT-2 (which is selected with that gate's GO).
4. Which provider signs B-EXT-3 receipts (provider attestation availability).
5. Region and whether the runtime is always-on or spawn-on-demand.
