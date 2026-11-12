# Phase A — closure record (local-infrastructure assurance)

Status: CLOSED by user direction at the LOCAL-INFRASTRUCTURE assurance level.
Bound artifacts:
- Normative design: r3-architecture-v3.1.md (SHA-256 0ceda564dac9596650d3b838ec0179a8226707bfc3ba70db6a505970c4e15a79)
- Acceptance checklist: r3-v3-checklist.md
- Human-review attestation: v3.1-human-review-attestation.md (user-authorized, hash-bound)
- Latest implementation commit: 94c7ea0f · CI 43234014522 (success) · 1,033 tests host + container · Ruff clean · working tree clean

## What is established (local assurance level)

1. Governance is executable: authorization and evidence-integrity requirements have
   enforcement mechanisms (evidence_lifecycle, witness_gate, bias_monitor, claims_gate,
   trust_root, witness_server, provider_receipt, runtime_image, independent verifier).
2. Evidence is independently verifiable: the independent verifier reconstructs and
   reproduces evidence digests from a clean clone (I1/I5).
3. Adversarial behavior is testable: single-key authorization, force-push attempts,
   witness shortfalls, fabricated-consistent stores without A10 receipts, runtime
   tampering, crash/concurrency/ENOSPC are rejected in the tested, composed scenarios
   (I2/I4/I3-local).

Phase A layers (locally validated): evidence lifecycle, independent verifier,
adversarial composition, crash/concurrency recovery, reproducibility, local protected
Git rehearsal, local two-key enforcement, clean-clone verification, content-addressed
image tamper detection.

## What is explicitly NOT established

- Cloud trust-domain boundary (third-party hosted witness, real two-person
  credentials on a protected branch, provider signing keys, deployment-grade content-
  addressed image) — UNTESTED.
- Any live planner experiment — NOT AUTHORIZED.
- Candidate adoption / production self-improvement / autonomous policy change —
  NOT AUTHORIZED.
- Autonomous learning — NOT DEMONSTRATED.

Local infrastructure is NOT equivalent to independent operational infrastructure.
Completing infrastructure does NOT automatically authorize using it for
experimentation or self-improvement.

## Separate permissions (preserved)

1. Infrastructure deployment      — separate GO (Phase B)
2. Synthetic integration testing  — separate GO (Scope)
3. Live experimental execution    — separate GO (not issued)
4. Candidate adoption             — NOT AUTHORIZED
5. Production policy modification — NOT AUTHORIZED
6. Autonomous learning claims     — NOT DEMONSTRATED

## Frozen evidence package

All Phase A code, tests, and records above are bound to the pinned v3.1 hash and commit
94c7ea0f. Any change to the package requires a new hash and re-review; Phase A is not
re-opened.
