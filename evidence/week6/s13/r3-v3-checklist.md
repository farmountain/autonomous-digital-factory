# S13-R3 — v3 design acceptance checklist (pinned referent)

Normative design: evidence/week6/s13/r3-architecture-v3.md
Pinned SHA-256: e4ed75d22eb25c972df2f464efdab729c0a36cb6ef2fdb69ef4e65b68cc1085e
(computed at consolidation; any re-write MUST produce a new hash and a new pinned
record — the old hash stays in history and its reviewer status is voided).

Status: consolidation COMPLETE (design only). Implementation NOT authorized. Live
calls BLOCKED. Human sign-off PENDING. Reviewer re-review of the exact v3 hash
(Claude, Grok, Gemini-if-obtainable) PENDING per the user's final gate.

## Checklist (V3-01..08) — each item must be evidenced in Phase A and verified by the
human reviewer against this list, plus the reviewer gating tests quoted in V3.

- [ ] V3-01 trust root: hostile argv/env/GIT_* launch matrix aborts with no PENDING;
  blob-SHA mismatch refuses with no PENDING; forced ref-rewind -> witnessed shortfall ->
  INVALID.
- [ ] V3-02 verifier: differential verifier (own dependency/lockfile boundary, clean
  clone, independent recount + digests, no store write) rejects a store a shared helper
  accepts; clean-clone recount disagreement rejects the report; seeded-fault corpus ->
  every fault FAIL.
- [ ] V3-03 lifecycle: kill -9 at every fsync boundary -> exactly one terminal per unit,
  recovered=true, UNKNOWN latency; cross-process writer lock prevents fork; torn tail
  bounded by the witness; mid-record corruption FAIL; orphan raw quarantined; ENOSPC-
  while-writing-ABORTED resolves deterministically.
- [ ] V3-04 checkpoints: rollback/fork/suffix-truncation/fabricated-suffix rows each
  have a passing adversarial test; publish-at-CAPTURED closes the seal-to-publish window.
- [ ] V3-05 validity: frozen thresholds (per-arm INCONCLUSIVE <=0.05, differential
  <=0.03, abort <=0.10) in the trust root before the first PENDING; ITT denominators;
  seeded selective-abort and differential-INCONCLUSIVE corpora -> INVALID, no
  confirmatory claim.
- [ ] V3-06 rubric: synthetic corpus + rubric frozen/witnessed BEFORE any S12 raw
  access (seed in trust root); LEGACY/confirmatory claim rejection test; rubric change
  after freeze voids Phase C.
- [ ] V3-07 runtime: hash/exec-race aborts (executed bytes == hashed bytes, single
  O_RDONLY|O_NOFOLLOW fd or content-addressed image); substituted wrapper /
  native-library / sitecustomize / GIT_OBJECT_DIRECTORY refuses start.
- [ ] V3-08 matrix + claims: capability rows tested; two-person review enforced for
  trust-root/pin changes; emitter exclusivity + verifier rejection; A10 residual
  mandatory in every report while unreconciled; unsupported-claim rejection.

## Human reviewer inputs (frozen, not chosen post-hoc)

- Confirm or amend the V3-05 numeric thresholds (defaults proposed above) and the
  V3-07 pin schema. Any amendment requires a new v3 hash and re-review.
- Verify every checklist item above is evidenced by real Phase A test output, not by
  description.
- Sign the acceptance record as a separate step; the signed record is the only
  preliminary to any later Phase A authorization.

## Not authorized by this consolidation

Source-code implementation, live planner calls, evidence-store mutation, baseline
replacement, candidate adoption, production self-improvement, autonomous policy change,
and autonomous learning. Generalization / autonomous learning remain NOT DEMONSTRATED.
