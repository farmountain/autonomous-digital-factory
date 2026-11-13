# Phase B — BytePlus external trust reference architecture (DESIGN, working assumption)

Status: DESIGN / WORKING-ASSUMPTION RECORD. BytePlus is ADF's PRIMARY external-cloud
candidate for the external trust plane; Alibaba Cloud is the fallback/secondary.
Base: frozen B-Integration checkpoint 56f0be3. Referent: phase-b-ext-milestone.md
(B-EXT-1..5), phase-b-ext-aws-blueprint.md (previous AWS-primary assumption, now
FALLBACK/secondary).

This record PROVISIONS NOTHING: it creates no account, resource, credential, or
cost commitment, incurs no spend, and changes no ADF authorization status.
"try BytePlus" was read as permission to EVALUATE and DESIGN around BytePlus only.
None of the external-trust gates is considered passed by a service existing.

## 1. Working assumption change

- Previous (AWS, 56f0be3): three AWS accounts, AWS-primary.
- Now (agreed direction, this session): BytePlus = primary external trust-plane
  candidate; Alibaba Cloud = fallback/secondary; AWS blueprint retained as the
  analogous fallback reference, not the target.
- The external trust plane and the ADF execution workers are SEPARATED: BytePlus
  hosts the witness, evidence, signing and verification infrastructure; Machine A
  (Singapore) continues to orchestrate experiments; execution workers remain
  replaceable (Machine A, Machine B, or another provider). The trust plane must
  not depend on the execution provider's honesty.

## 2. Geographic boundary (architectural correction, recorded)

BytePlus's official regional documentation identifies its Southeast Asian compute
region as Asia Pacific (Johor), ap-southeast-1 (enabled APIs). It does NOT list a
Singapore region. Consequences recorded for ADF:

- Primary external trust infrastructure physically resides in Johor, Malaysia.
- Machine A (Singapore) connects to Johor over HTTPS.
- This is a regional deployment, NOT Singapore data residency.
- The region has three documented availability zones for its load-balancing
  infrastructure.
- Johor is ACCEPTABLE for the initial external trust experiment, PROVIDED the
  geographic boundary is explicit and documented here and retained in evidence.

## 3. BytePlus architecture (agreed topology)

Machine A — Singapore: development + orchestration (Hermes, AAO, Claude Code, Git,
experiment runner).

BytePlus — Johor (primary candidate): compute (ECS or managed) for witness API,
receipt validation, verifier orchestration; TOS object storage; KMS asymmetric
signing; TLS/audit log collection.

Machine B — existing desktop (Tailscale-connected): independent verifier and
recovery test node — independent evidence reconstruction, backup validation,
operational recovery testing, secondary trust root holder.

Design principle (mandatory): Machine A must NOT have permission to rewrite sealed
evidence, alter witness history, or change the verifier's trust configuration.

## 4. BytePlus capability verification (as of this design)

A. TOS (evidence storage) — SUPPORTED per documentation; WORM semantics not yet
   independently established.
   - Object versioning, WORM retention policies, multi-AZ in Johor, server-side +
     custom-KMS encryption, object log analysis via Torch Log Service.
   - Proposed buckets (all WORM): adf-raw-evidence, adf-witness-events,
     adf-sealed-results, adf-audit-logs (separate write perms), adf-recovery
     (separate credentials).
   - OPEN: precise WORM retention modes, privileged-deletion behavior, and
     account-level recovery guarantees must be TESTED against B-EXT-1 acceptance;
     do not infer them from the WORM label.

B. KMS (cryptographic signing) — SUPPORTED, strong candidate.
   - RSA-2048/3072/4096; ECDSA P-256/384/521; SIGN_VERIFY; software and HSM
     protection; AsymmetricSign / AsymmetricVerify APIs.
   - Enables replacing the HMAC-based integration assurance with asymmetric signing.
   - Proposed key separation (NOT all under one deployment identity):
     K1 witness event signing (witness service) · K2 two-person authorization
     (authorization service) · K3 evidence manifest signing (evidence sealing
     service) · K4 verifier trust anchor (independent verifier).
   - Use asymmetric keys for SIGNATUREs; keep encryption keys separate.
   - Provider-issued receipts MUST still be signed by the actual execution
     provider, not by BytePlus KMS (see B-EXT-3).

C. IAM and audit — PARTIALLY established.
   - BytePlus IAM: independent users, custom policies, cross-account trusted
     roles; documentation recommends avoiding routine root-account operations.
   - TOS log analysis via Torch Log Service (7-day default retention; longer
     configurable at cost).
   - OPEN (validation tasks, not rejection reasons): account-wide
     management-event audit coverage matrix; storage access logs exported to a
     SEPARATELY controlled destination; a retention policy an ordinary admin
     cannot delete; a separate admin who cannot change the verifier trust root.

## 5. External-gate mapping (BytePlus)

| Gate | BytePlus implementation | Assessment |
|------|--------------------------|------------|
| B-EXT-1 | Compute + TOS WORM + audit | Needs deployment test (not passed) |
| B-EXT-2 | External protected Git host | Separate provider required (NOT AWS/BytePlus-native) |
| B-EXT-3 | Provider asymmetric receipt + KMS verification | Provider key provenance needed |
| B-EXT-4 | Immutable runtime + clean verifier | Needs deployment test |
| B-EXT-5 | Multi-AZ, recovery copy, key rotation | Needs operational rehearsal |

BytePlus provides the building blocks; NO gate passes merely because a service
exists. Each still needs its own explicit acceptance evidence and GO.

## 6. Agreed deployment direction

B-EXT-1 FIRST, expandable to five gates. "Minimal" means FEWER DEPLOYED
COMPONENTS — not weaker trust requirements and not a throwaway architecture.
Do not build a miniature monolith that must be replaced when B-EXT-2..5 arrive.

Staged sequence (each stage its own GO and external evidence):
- Stage 0 — BytePlus account + regional capability validation (eligibility, Johor
  availability, billing, TOS WORM modes, KMS signing algorithms, audit). No
  application deployment.
- Stage 1 — B-EXT-1 witness + evidence service (witness API, TOS evidence store,
  independent verification endpoint). Test restart, concurrent writes, tamper,
  deletion attempts, recovery, reconstruction from Machine B.
- Stage 2 — B-EXT-2 protected Git (independently hosted service, real server-side
  two-person authorization).
- Stage 3 — B-EXT-3 provider signatures (asymmetric + validated public-key
  provenance, replacing HMAC).
- Stage 4 — B-EXT-4 runtime (immutable image, independent trust pin, clean-admin
  verification).
- Stage 5 — B-EXT-5 DR (backup restore, trust-root rotation, key loss, witness
  compromise, replay).

## 7. Expansion seams (design for B-EXT-2..5 without rebuild)

The B-EXT-1 interfaces are deliberately bounded so the other gates slot in:
- Witness/evidence boundaries are provider-neutral interfaces (an abstract
  witness service, evidence store, and verifier), so the underlying BytePlus
  compute/TOS could be swapped for Alibaba or another provider later.
- Key separation (K1..K4) is fixed at the interface level now; B-EXT-3 and B-EXT-5
  add keys/provenance without re-architecting B-EXT-1.
- The audit sink and cross-account trust roles are designed in B-EXT-1 so the
  audit-export (B-EXT-3) and DR sampling (B-EXT-5) reuse them.
- Machine B is the secondary verifier/recovery node from Stage 1, so B-EXT-5's
  recovery node already exists.

Portability requirement: provider-neutral interfaces so the design can move beyond
BytePlus; Alibaba Cloud is the recorded fallback.

## 8. Cost approach (hard ceiling, no estimate yet)

No monthly cost estimate is given yet: BytePlus pricing and regional availability
must be checked against actual configuration choices. For the first demonstration
only: one small compute instance; a small private versioned WORM bucket; a small
number of asymmetric KMS keys; minimal TLS log collection; restricted HTTPS-only
access; Machine B is the existing desktop. The initial budget is a HARD CEILING,
not an open-ended commitment; no cloud spend exists until a gate is provisioned.

## 9. Notion record note

A private Notion planning page was created by the user:
"ADF External Trust Roadmap — BytePlus B-EXT-1 First, Expandable to Five Gates"
(notion id 417ce9e8954181979ba5de79b7eb1c81). The page is org-gated (Han Learning
Journey) and was NOT independently readable from this coding session; this repo
record captures the same agreed items from the session directive.

## 10. Governance unchanged

- External infrastructure deployment: NOT AUTHORIZED (per-gate GO required).
- Live planner execution, candidate adoption, production policy modification:
  NOT AUTHORIZED.
- Autonomous learning: NOT DEMONSTRATED.
- This design creates no account, resource, credential, cost, or live execution.
