# S13-R3 — Normative Design v3 (consolidated)

Status: consolidated normative DESIGN ONLY. Authorized: S13-R3 design consolidation.
NOT authorized: any source-code implementation, live planner call, evidence-store
mutation, baseline replacement, candidate adoption, or production self-improvement.
This document supersedes r3-architecture.md (Revision 2) for design purposes and is
the single hash-pinned referent for Phase A. Its committed SHA-256 is recorded in the
acceptance-checklist record so reviewer and human verification bind to one artifact.

Reviewers consolidated: Claude (APPROVE-WITH-CONDITIONS) and Grok (AMEND, all three
captured challenges). Every requirement below exists because a reviewer demanded it;
nothing is asserted without a falsifiable test wherever a reviewer required one.

## V3-01 — Trust root and witness protocol

- A human reviewer holds the authority to create the trust root. The runner NEVER
  creates or re-pins it.
- Trust-root commit SHA is passed to the runner at launch via a controlled channel
  (argv or a read-only env), never from a writable file. The human also hands over the
  SHA-256 of the trust-root BLOB.
- Resolution: `git rev-parse --no-replace-objects <sha>^{commit}` (never a ref name);
  GIT_DIR, GIT_OBJECT_DIRECTORY, GIT_ALTERNATE_OBJECT_DIRECTORIES are pinned to known
  empty/absent values; the object store is the read-only clone. The blob SHA-256 check
  runs on the resolved blob, so an object injected via an alternate store still fails.
- The trust root carries: prereg v1.1 digest; experiment identity (units, arms, spec
  digests, arm-assignment seed, expected counts); schema version; pinned module hashes
  (store, rubric, verifier, runner, parsers, plan grammar, prereg schema, price table,
  dependency lockfile, interpreter and git versions); the frozen numeric thresholds;
  a nonce and a run-authorization window.
- Witness: an append-only log OUTSIDE the runner's capability (a reviewer-held log or
  an append-only ref the runner cannot force/rewrite). The runner can only publish to
  it. PENDING head is published before the first call; the tail after each seal;
  nonce consumption is witnessed. The witness timestamp, not the runner's clock, is
  authoritative for all ordering claims.
- OS confinement: code and trust-root mounts are read-only to the runner; write access
  only to the evidence directory; launch under a controlled EnvironmentFile that the
  evidence-dir owner cannot modify.
- Falsifiable tests: hostile argv/env/GIT_* matrix (incl. GIT_OBJECT_DIRECTORY and an
  alternate and a writable EnvironmentFile) must abort with a distinct trust-channel
  violation before any PENDING; blob-SHA mismatch must refuse with no PENDING written;
  forcing the published ref to an earlier tip must produce a witnessed shortfall that
  marks the experiment INVALID.

## V3-02 — Independent verifier contract and differential implementation

- The verifier is a SEPARATE implementation from the runner/store, with its own
  dependency and lockfile boundary and its own pinned environment. It may share NO
  hashing/serialization/git-parsing helper with the store (shared helpers must be
  listed and dual-implemented).
- It is run by the reviewer or CI in a clean clone of the exact commit the human
  supplied, against COPIES of the store, trust root and checkpoint. It holds no write
  permission over the evidence store.
- It independently re-derives: chain integrity over every lifecycle record; every
  numerator/denominator by recounting raw SEALED rows with its own counting code; the
  claim's canonical digest; the pin set from the trust-root BLOB.
- Differential testing: a seeded-fault corpus is run through BOTH implementations; any
  defect the store accepts, the verifier must FAIL. A store that is valid under a
  shared helper but invalid under the verifier's second parser must be rejected.
- Falsifiable tests: give the verifier a chain-consistent store whose tail is absent
  from the human-signed trust root -> FAIL; patch the store's recount writer and give
  the verifier the same rows -> the verifier's independent recount must disagree -> FAIL;
  any report whose acceptance record lacks the verifier's own recount digest is
  rejected by the emitter.

## V3-03 — Evidence state model, transition table and WAL mapping

- One hash-chained log carries EVERY lifecycle record: PENDING, CAPTURED, VERIFIED,
  SEALED, ABORTED, RECOVERY. The WAL is the single source of truth and is chained; the
  manifest is derived from it and verified against it.
- Lifecycle: PENDING -> CAPTURED -> VERIFIED -> SEALED; PENDING -> ABORTED;
  CAPTURED -> VERIFIED -> ABORTED; VERIFIED -> SEALED. Every row carries unit_id,
  attempt_no, prereg digest, arm, spec digest, timestamps (witness-stamped), and the
  chain link (seq, prev_anchor, anchor).
- At most one non-ABORTED terminal per unit. run_id is unit_id + attempt_no + a
  random nonce; no run identity is a content substring (no run-1/run-10 collision).
- Torn tail: a strict prefix after the last fsynced record is a deterministic, LOGGED
  truncation bounded by the witness tail; anything else (mid-record corruption) is FAIL
  fail-closed (never "best effort"). Orphan raw (no chained meta) is quarantined under
  an ABORTED run, never adopted. Recovered rows carry recovered=true and UNKNOWN
  latency.
- Write discipline: atomic append + fsync (file then directory); a cross-process,
  crash-safe writer lock (flock on a lock file that survives), so two processes cannot
  fork seq; a malformed record returns FAIL.
- ENOSPC while writing ABORTED is handled by logging the failure and leaving the store
  in a state a subsequent run can resolve deterministically (idempotent recovery).
- Falsifiable tests: kill -9 at every fsync boundary; after restart exactly one
  terminal per unit, recovered rows recovered=true with UNKNOWN latency; two writers
  racing must not produce a forked chain; a torn tail truncates only at the witness
  tail and logs it; mid-record corruption is FAIL; orphan raw is quarantined.

## V3-04 — Checkpoint, rollback, fork and suffix-truncation threat model

| Attack | Detection / prevention | Residual |
|---|---|---|
| Mid-chain deletion | single chain over all lifecycle records + witness | none (in-scope) |
| Rollback (suffix truncated after last checkpoint) | expected_count declared in trust root + witness tail; shortfall -> INVALID | seal-to-publish window closed by publish-at-CAPTURED |
| Fork (two chains/terminals per unit) | witness tail single + cross-process writer lock; exactly-one-terminal rule | none (in-scope) |
| Suffix fabrication with withheld publish | count-matching fabricated suffix fails because the witness requires the tail publish (forced push-only, externally witnessed) | if the witness is compromisable (out of threat scope) |
| Checkpoint publish withheld by runner | mandatory publish of PENDING head before call and tail after each seal; unrecreated -> INVALID | requires A10 for fabricated bytes |
| Selective abort bias | see V3-05 numeric thresholds + differential + invalidations | bounded, not eliminated |
| Fabricated raw with valid chain | only A10 provider reconciliation; otherwise the residual stays explicit | accepted residual, machine-readable |

## V3-05 — Experiment validity and selective-abort policy

- Intention-to-treat: claim denominators are ALL preregistered units; ABORTED and
  INCONCLUSIVE remain in every denominator.
- Frozen (pre-registered, in the trust root before the first PENDING; a later change
  voids the experiment):
  - max per-arm INCONCLUSIVE fraction = 0.05
  - max differential INCONCLUSIVE (|armA - armB|) = 0.03
  - max per-arm abort rate = 0.10
- Invalidations (experiment INVALID, no confirmatory claim): any per-arm INCONCLUSIVE
  above 0.05; or differential above 0.03; or any arm abort rate above 0.10; or evidence
  of non-random aborts with respect to arm or outcome proxies (selective-abort test).
- Selective-abort adversarial test: a seeded corpus with a known fraction selectively
  aborted after CAPTURED but before SEALED, concentrated on one arm; the experiment
  must be INVALID even if the numeric abort rate is below threshold when the aborted
  set is non-random w.r.t. arm or outcome proxies.
- A differential INCONCLUSIVE check is a pre-registered procedure whose p-value / CI is
  itself a typed claim; UNKNOWN stop_reason caps completeness-dependent labels at
  INCONCLUSIVE; a plan-shaped prefix of truncated output never validates as a valid plan.
- Thresholds are defaults proposed for human review; the human reviewer freezes them in
  the trust root. They are never chosen after observing results.

## V3-06 — Arm-blind rubric and synthetic corpus freeze protocol

- The rubric is arm-blind: its inputs exclude arm, run_id, spec, and it is applied
  before any arm join.
- S12 raw is authenticated against a pre-S13 ledger digest where one exists; any row
  without an authenticated ledger digest is excluded from all rubric-development
  artifacts with a chained proof of exclusion.
- FREEZE ORDER (enforced, not procedural): (1) the synthetic ground-truth corpus is
  generated from a seed in the trust root and frozen + witnessed; (2) the rubric is
  validated ONLY against that pre-frozen synthetic corpus; (3) the rubric digest is
  pinned in the trust root; (4) only THEN is any S12 raw made accessible; (5) Phase C
  (regeneration) runs. Any rubric change after corpus freeze voids Phase C.
- Regenerated S12 labels are LEGACY/EXPLORATORY, excluded from confirmatory gates; a
  claim's evidence_class must equal the weakest cited row; a confirmatory claim citing
  an unauthenticated/LEGACY row is REJECTED by the emitter and verifier.
- Falsifiable test: an actor attempting to emit a confirmatory claim citing a LEGACY or
  unauthenticated S12 row must be rejected; the rubric pin must precede any S12 access.

## V3-07 — Runtime and load-path pinning with TOCTOU protection

- Pin set: parsers, plan grammar, prereg schema, price table, independent verifier,
  dependency lockfile (with hashes incl. native wheels), interpreter and git versions,
  allowed model ids.
- Load-time integrity closes the TOCTOU window: a pinned module is hashed and executed
  from a SINGLE open-file-description opened O_RDONLY|O_NOFOLLOW with no intervening
  close, so the bytes hashed are the bytes executed (or run from a read-only
  content-addressed image). process-tree / /proc/<pid>/maps is checked after start:
  any .so, .pth or sitecustomize present must match a pin.
- user-site, .pth, sitecustomize and PYTHONPATH are disabled; GIT_OBJECT_DIRECTORY and
  alternates are enumerated and pinned (see V3-01).
- Model snapshot id and provider request-id are bound into CAPTURED meta BEFORE the
  provider call returns; allowed model ids pinned; a response outside the set
  quarantines the unit and counts toward the abort threshold.
- Falsifiable tests: a race that replaces a pinned module between hash and exec must
  abort (executed bytes = hashed bytes); a substituted interpreter wrapper or
  unexpected native library / sitecustomize must refuse to start.

## V3-08 — Capability matrix, claim authorization, residual-risk register

Capability matrix (every non-empty subset of axes is assigned a cell: in-scope /
residual / detector):
  Axes: code-write (C), trust-root-commit (T), witness-publish (W), evidence-dir-write
  (E), provider-key (P), OS-exec (O).

  - {C,E}: P3 runner default. Detector: independent verifier from a clean clone against
    the witness. In-scope: detects alter/delete/reorder/rollback/re-pin/emissions.
  - {C,E,W} or {C,E,T} or {C,E,W,T}: outside the P3 claim; residual (witness-compromise
    or trust-root-compromise) recorded in the register; needs the human two-person
    review and the out-of-band channel.
  - {C,E,P}: provider key held; A10 reconciliation mandatory; a provider compromise can
    fabricate bytes — residual recorded; strongest claim stays "unmodified since
    capture" unless a provider-signed receipt binds request-id + model snapshot +
    completion hash.
  - {O} or any superset: residual (OS exec) — delivery of the OS boundary is
    implementation-time (read-only mounts, lock, image), recorded as an
    implementation-time gate, not an in-process guarantee.

Claim authorization (V3-08 + V3-02): a claim is emitted ONLY from an approved record
whose re-derived numerator/denominator equals an independent verifier recount (its own
digest bound into the approval), asserting a whitelisted claim type tied to axis, with
an evidence_class gate and no free-text path. The report emitter is the sole writer of
the report location, and the verifier rejects any report lacking a valid approval
(either condition suffices).

Residual-risk register (explicit, machine-readable in every report):
  1. Fabricated provider-side bytes without an A10-signed receipt -> "unmodified since
     capture; NOT provider-produced" (mandatory in every claim while unreconciled).
  2. Witness or trust-root ceremony compromise -> out of in-process scope; two-person
     review + clean-clone pin re-derivation is the control.
  3. Reviewer failure -> two-person review; reviewer re-derives pins from a clean clone.
  4. Selective-abort within frozen thresholds -> bounded, not eliminated; reported as a
     bias signal.
  5. Rubric epistemic contamination by its authors' prior S12 exposure -> fenced
     (LEGACY class, exclusion, synthetic-only validation), not claimed removed.
  6. OS-exec / supply-chain -> closed only at implementation time by the V3-07 image/
     mount/lock delivery; recorded as an implementation-time gate.
Two-person review is REQUIRED for any trust-root or pin change; a single-reviewer
change is rejected by process.

## A10 (preserved, bounded)

Captured bytes are authenticated as UNMODIFIED SINCE CAPTURE. They are NOT established
as PROVIDER-PRODUCED unless an independently authenticated provider receipt (request-id
+ model snapshot + completion hash, provider-signed) is stored in CAPTURED meta and
checked by the verifier. Every report carries the residual sentence verbatim while
unreconciled.

## Recovery ordering (contradiction resolved)

The normative sequence, in this order, with the failing-store guarantee:
  1. READ-ONLY VERIFY the existing evidence prefix and chain against the witness and
     trust root. If this fails: write NOTHING to the evidence store (no recovery, no
     ABORTED records), return FAIL, leave the store byte-for-byte unchanged.
  2. RECOVER: ONLY on a verified store, reconcile PENDING/CAPTURED per the transition
     table (ABORTED) and SEAL-vs-ABORT rule (a VERIFIED row seals; an unverified row
     aborts), idempotently and logged.
  3. RE-VERIFY the recovered state independently (V3-02 verifier).
  4. SEAL or ABORT only through the explicit verified transitions.
A failed integrity check writes nothing to the failing store. This removes the §7(c)
contradiction Grok called UNRESOLVED and Claude PARTIALLY RESOLVED.

## Acceptance checklist (V3-01..08 -> reviewer gating tests)

- V3-01: hostile launch matrix aborts with no PENDING; blob mismatch refuses; forced
  ref-rewind -> witnessed shortfall -> INVALID.
- V3-02: differential verifier rejects a store a shared helper accepts; clean-clone
  recount disagree -> report rejected; no write permission over the store.
- V3-03: kill -9 at every fsync boundary -> one terminal/unit, recovered=true, UNKNOWN
  latency; writer-lock prevents fork; torn tail bounded by witness; mid-record FAIL;
  orphans quarantined.
- V3-04: rollback/fork/suffix-table rows each have a working adversarial test.
- V3-05: seeded selective-abort and differential-INCONCLUSIVE corpora -> INVALID, no
  confirmatory claim; all denominators ITT.
- V3-06: corpus+rubric freeze BEFORE S12 access; LEGACY/confirmatory rejection test;
  rubric change after freeze voids C.
- V3-07: hash/exec race aborts; substituted wrapper/native/sitecustomize refuses start.
- V3-08: capability-row tests; two-person review enforced; A10 residual mandatory;
  unsupported-claim rejection at the emitter/verifier.
Human reviewer verifies every checklist item and every threshold before any Phase A GO.
