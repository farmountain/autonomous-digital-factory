# S13-R3 — v3 design acceptance checklist (pinned referent)

Normative design: evidence/week6/s13/r3-architecture-v3.1.md
Pinned SHA-256 (v3.1): 0ceda564dac9596650d3b838ec0179a8226707bfc3ba70db6a505970c4e15a79
Supersedes: r3-architecture-v3.md (SHA-256 e4ed75d2…), whose Grok-v3 findings are
closed by the V3.1-1..V3.1-6 amendments and mapping table in v3.1.
(any re-write MUST produce a new hash and a new pinned record — the old hash stays in
history and its reviewer status is voided).

Status: v3.1 amendment COMPLETE (design only). Grok v3 re-review = AMEND, closed by
v3.1 (V3.1-1..6). Claude v3/v3.1 re-review skipped per user decision (no longer a
prerequisite). Grok's seven gating tests are NORMATIVE IMPLEMENTATION ACCEPTANCE
CRITERIA for Phase A. Implementation NOT authorized. Live calls BLOCKED. Human
sign-off PENDING.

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

## Grok v3 gating tests (must gate Phase A, in addition to V3-01..08)
(normative IMPLEMENTATION ACCEPTANCE CRITERIA per v3.1)

- [ ] Hostile witness matrix (force-push, tip rewrite, EnvironmentFile/mount/tamper, writable local
      witness) aborts with no PENDING and produces a witnessed shortfall -> INVALID.
- [ ] Per-attempt PENDING (nonce witnessed) is published before EVERY planner invocation including all
      retries; absence or post-call publish fails closed.
- [ ] Verifier rejects a fully chain-consistent, count-matching, witness-tailed fabricated store unless a
      valid A10 provider receipt is present and checked; residual sentence mandatory otherwise.
- [ ] Single-FD (or mandatory content-addressed image) hash-or-exec race aborts (executed == hashed);
      unexpected .so / interpreter wrapper / sitecustomize refuse start; /proc/maps check present but not
      relied on as prevention.
- [ ] Selective-abort corpora that stay inside the 0.05/0.03/0.10 thresholds and appear random under the
      seeded test still invalidate confirmatory claims (or the bias residual blocks emission).
- [ ] Trust-root / pin change rejected by a cryptographic or multi-party mechanism (not only documented
      process); a single-credential change fails.
- [ ] All the above evidenced by real test output against the pinned v3 hash, human-reviewed, before any
      Phase A GO.

## Human reviewer inputs (frozen, not chosen post-hoc)

- Confirm or amend the V3-05 numeric thresholds (defaults proposed above) and the
  V3-07 pin schema. Any amendment requires a new v3 hash and re-review.
- Verify every checklist item above (V3-01..08 + Grok gating tests) is evidenced by
  real Phase A test output, not by description.
- Sign the acceptance record as a separate step; the signed record is the only
  preliminary to any later Phase A authorization.

## Not authorized by this consolidation

Source-code implementation, live planner calls, evidence-store mutation, baseline
replacement, candidate adoption, production self-improvement, autonomous policy change,
and autonomous learning. Generalization / autonomous learning remain NOT DEMONSTRATED.
