# Week 6 · S13-R2 follow-up — Architecture & Threat Model (Phase 0 design)

Scope: read-only design document produced under the authorized follow-up. No code
changes. Purpose: establish a single integrated execution-and-evidence control
boundary and obtain independent architecture review BEFORE implementation.

## Design principle

No individual module may declare itself trustworthy. Trust is established across
independently verifiable boundaries: a module verifies claims about OTHER modules'
artifacts, never only its own.

## 1. Independent trust root

A human-committed Git object (a `trust-root.json` committed by a reviewer with
`workflow`/commit authority, never by the runner) carries:

- preregistration v1.1 digest,
- experiment identity (run id prefix, arms, spec digests),
- schema version (of both prereg and evidence record),
- pinned SHA-256 of: artifact store module, rubric module, claims module, runner module,
- a nonce/timebound.

The runner READS this via `git show <ref>:<path>` and verifies the blob is committed
(matches a signed tag or a reviewer-specified commit SHA provided out-of-band).
The anchor and pin are never regenerated from the working tree, so the runner cannot
re-pin its own artifacts (M7/B3 fix).

## 2. Transactional evidence lifecycle

Lifecycle per run: `PENDING → CAPTURED → VERIFIED → SEALED`.

- PENDING: written (fsync) to a WAL before the planner call; carries run_id, prereg
  digest, arm, spec digest, start time.
- CAPTURED: raw bytes written (exclusive create), fsync file + dir; metadata written,
  fsync; CHAINED manifest entry (seq, run_id, sha256, meta_hash, prev_anchor, anchor).
- VERIFIED: independent check that raw digest == meta.sha256 and the chain entry is
  consistent (against the EXTERNAL checkpoint: committed tail_anchor + count).
- SEALED: a terminal record binds outcome (from the evidence-derived evaluation),
  cost, latency, parser results, and the verified chain anchor.

Recovery semantics: on restart, any PENDING without a following CAPTURED terminal is
reconciled as `PENDING_LOST → run marked ABORTED` (never replayed under the same
run_id); any CAPTURED not yet SEALED is re-VERIFIED then SEALED or ABORTED. No run_id
is reused; unique run identity uses a random nonce, not a content substring.

Write discipline: atomic appends with fsync; per-store writer lock (single-writer
mutex/process lock) so concurrent writers cannot fork seq; every manifest line is
schema-checked and a malformed line returns FAIL (fail-closed), never raises to a
partial state.

## 3. Evidence-derived evaluation

Pipeline: raw output → arm-blind classification → independent legacy/hardened parser
evaluation → planner-quality evaluation → cost accounting.

- No inherited S12 labels: every classification is derived from the rubric on raw
  output + stop_reason + usage. Where raw evidence is absent → INCONCLUSIVE; never
  manufactured certainty.
- Plan detection is anchored/structured (detect a plan-block by a plan grammar, not
  keyword heuristics) and arm-blind. stop_reason is a required input; an empty/None
  stop_reason is UNKNOWN (not normal).
- Cost: separates per-run, per-task and per-plan-length comparisons; pooled and
  per-arm figures are reproduced in automated tests; billing stays explicitly
  separate.

## 4. Typed claim authorization

Claims are structured + typed with validated fields before the checkpoint:

- numerator/denominator must be integers with 0 ≤ numerator ≤ denominator; NaN/inf/
  non-numeric rejected at construction (typed, not compared).
- statement is restricted to a template derived from the structured fields (no free
  prose path).
- criterion set is DERIVED from the frozen prereg's acceptance_gates (not
  caller-supplied).
- the reporting checkpoint is MANDATORY: the runner calls it and refuses to emit any
  report without an APPROVED claim record; artifact_sha256, evidence_class, axis,
  arm, spec_digest are validated and axis is tied to claim_type.

## 5. Execution boundary

The runner's entrypoint is a single guarded function that REFUSES unless, in order:

1. prereg is frozen and loaded via its schema + embedded-digest check;
2. the external trust root (Section 1) matches the prereg digest, schema version and
   pinned module hashes;
3. the evidence store passes a pre-run integrity check against the committed
   checkpoint;
4. all live calls are authorized (authorization gate) and the run budget/stopping
   preconditions hold;
5. pending recovery reconciliation has settled before any new PENDING is written.

A crash at any point between 1-5 yields NO_EFFECT (refused run), never a partial
valid experiment.

## Threat model

Assets: prereg digest, experiment identity, pinned module hashes, raw bytes, WAL,
chain manifest, metadata, checkpoint (tail,count)/trust root, classification,
claims/reports.

Adversaries (capability model):
- P1 accidental corruption / crash (power loss, partial write): handled by fsync,
  atomic append, WAL + recovery reconciliation.
- P2 software bug within a single module: bounded by fail-closed checks and by each
  other module independently re-verifying the module's outputs.
- P3 dishonest/buggy runner with working-tree write access, WITHOUT commit
  authority: cannot recompute the trust root or checkpoint (they are committed
  objects); cannot re-pin modules; any artifact tamper is caught by the pinned
  module hashes + chain + committed checkpoint.
- P4 malicious actor WITH commit authority over the runner path: out of scope of
  the hash-chain trust; the trust root must carry a human signature (signed tag /
  reviewer commit SHA) so even commit-write of the file by the runner path is not
  silently accepted — a reviewer-held out-of-band SHA is required. Documented as a
  residual limitation, not solved in-process.

Boundary guarantees (what the design claims):
- A P3 adversary cannot produce a valid, SEALED report without detection.
- Recovery never converts uncertainty into a valid outcome (PENDING/ABORTED).
- Claims are typed and mandatory; an unapproved or malformed report cannot be emitted
  by the boundary.
- No module trusts its own outputs; every SEALED record is verifiable against the
  committed trust root + checkpoint by an independent verifier.

Residual limitations (explicit):
- P4 (whole-chain rewrite by an authorized committer) requires the out-of-band human
  trust root, which is a procedural control, not an in-process one.
- Billing reconciliation still requires provider usage capture (M1) — out of scope
  of this boundary, tracked separately.
- Reconstructing S12 classifications: where S12 raw bytes are absent, S12 rows must
  remain INCONCLUSIVE; no manufactured historical certainty.

## Blocker → proof mapping

| Blocker | Mechanism (this design) | Required proof |
|---|---|---|
| B3 store pin | external git-object trust root; committed checkpoint (tail,count) required, no defaults | adversarial test: pin-less call → FAIL; tampered committed pin → FAIL |
| B3 tamper coverage | chain over raw + all manifest fields (sha256, meta_hash, seq, prev, anchor); verify_pair test | test edits raw + manifest field together → FAIL; deletion/rollback/orphan → FAIL |
| B2 plan detection | anchored/structured plan grammar, arm-blind; stop_reason required, empty=UNKNOWN; stop_reason before "?" | adversarial valid-plan/refusal/truncation/clarification cases |
| M7 freeze boundary | prereg digest bound into every raw artifact + trust root; runner refuses without it | runner-enforced readiness test; digest-binding test |
| M8 claims | typed numerics, template statement, criterion set from prereg, mandatory checkpoint | NaN/inf/7/3/non-numeric/free-text → REJECT; approved typed claim → APPEND |

## Phase plan (executed in later authorized phases)

A0. Trust-root ceremony dry run + witness setup (before any code).
A. Implement Section 1-6 modules against this design (offline).
B. P3-capability red-team pass + automated adversarial tests exercising the §7
   execution-boundary entrypoint (not just unit modules).
C. Regenerate S12 evidence-derived classifications from available raw evidence; rows
   without raw bytes remain INCONCLUSIVE. Rubric is pinned in the trust root BEFORE
   Phase C (rubric pin precedes C); a rubric change after seeing C voids C.
D. SHA-bound package → independent verifier + Claude inspection → human reviewer
   sign-off → only then a future explicitly-authorized live experiment.

Design approval is not authorization for implementation or live calls.

---

## Revision 2 — amendments applied (from the independent architecture review, AMEND verdict)

The following adoption records how each blocking amendment from
review-claude-r3-architecture.md is incorporated into this design. Unless stated,
each is now a design requirement, not a suggestion.

A1 [§1, threat] Trust channel: the human passes the trust-root commit SHA at launch
   via argv/env, never from a writable file; resolved with `git rev-parse <sha>^{commit}`
   (not a ref name), `--no-replace-objects` set, GIT_DIR/alternates ignored; signed
   tags verified against a keyring outside the runner's write scope; the reviewer also
   hands over a SHA-256 of the trust-root BLOB; "no commit authority" is an OS property:
   code and trust-root mounts are read-only to the runner, write access only to the
   evidence dir.
A2 [new §6] Independent verifier (separate module, pinned at the human-held SHA) run by
   the reviewer/CI in a clean checkout against copies of the store, trust root and
   checkpoint; shares no helpers with the store (or is a differential second
   implementation). The P3 guarantee is restated as "detection by this verifier"; the
   §5/§7 in-process guard is demoted to a P1/P2 safeguard.
A3 [§1,§2] Checkpoint cadence: the runner holds a push-only publish capability to an
   append-only ref namespace (no force/delete) or a reviewer-held witness log; publishes
   the PENDING head before the call and the tail after each seal; the trust root
   pre-declares the unit schedule and expected counts so suffix deletion shows as a
   shortfall.
A4 [§2] One chain for every lifecycle record (PENDING, CAPTURED, VERIFIED, SEALED,
   ABORTED, RECOVERY); the WAL's source-of-truth relationship declared; a legal-
   transition table added; torn-tail rule = strict prefix after the last fsynced record
   → deterministic logged truncation (mid-file corruption stays FAIL); orphan raw is
   quarantined under an ABORTED run, never adopted; recovered rows carry recovered=true
   and UNKNOWN latency; ENOSPC-while-writing-ABORTED handled; recovery is idempotent
   and logged.
A5 [§2,§3] unit_id / attempt_no and intention-to-treat: the prereg enumerates units and
   commits the arm-assignment seed; at most one non-ABORTED terminal per unit; ABORTED
   and INCONCLUSIVE stay in all denominators; an abort-rate threshold makes the
   experiment INVALID; replacement policy is preregistered or there is none.
A6 [§3,§4] Experiment-level abandon rule: preregistered INCONCLUSIVE-coverage thresholds
   per arm plus a differential check; UNKNOWN stop_reason caps completeness-dependent
   labels at INCONCLUSIVE; a plan-shaped prefix of truncated output never validates as
   a valid plan; claim denominators are all preregistered units, coverage shown.
A7 [§3, Phase C] S12 evidence class: S12 raw is authenticated against ledger digests
   from a pre-S13 commit where one exists; regenerated S12 labels are LEGACY/EXPLORATORY,
   excluded from confirmatory gates; claim.evidence_class equals the weakest cited row;
   the rubric is frozen in the trust root before Phase C; rubric validity is checked on
   a synthetic ground-truth corpus, never on S12.
A8 [§4,§5,§7] Claims recomputed, not asserted: numerator/denominator must equal a
   recount from SEALED rows; the approval record is a chained digest of canonical
   claim, chain anchor and prereg digest; the report emitter renders only from an
   approved record (sole write access to the report location, or the verifier rejects
   any report lacking a valid approval); every gate reported (PASS/FAIL/INCONCLUSIVE),
   no free-text path; typing hardened: bool rejected, denominator ≥ 1, thresholds
   compared by integer cross-multiplication, frozen immutable objects, enum/regex on
   string fields.
A9 [§1,§5] Pin set widened and load-time gaps closed: parser versions, plan grammar,
   prereg schema, price table, independent verifier, dependency lockfile, interpreter
   and git versions all pinned; hash the bytes actually loaded (read, hash, then exec)
   or run from a read-only content-addressed image; user-site, .pth, sitecustomize and
   PYTHONPATH disabled; model snapshot id and provider request-id recorded in meta;
   allowed model ids pinned.
A10 [Residuals, M1] Provider-usage reconciliation promoted to a provenance control: a
   dedicated API key; the provider-side request count and usage are reconciled against
   the PENDING count. If this cannot be established, the residual is stated outright:
   raw bytes are authenticated as unmodified since capture, NOT as provider-produced.

Required adoptions: (i) nonce/timebound separated — run-authorization window is
distinct from verification validity, which does not expire; expiry is not enforced
against the runner's wall clock; nonce consumption is witness-checked or the nonce
dropped. (ii) P3-capability adversarial tests: forged local commit/ref, refs/replace,
snapshot rollback, suffix truncation, forked store, monkeypatched guard; kill -9 and
fault injection at every fsync boundary; a fabricated-raw-with-valid-chain case
documented as undetectable without A10. (iii) §7 refusal semantics per step: recovery
has effects so it is idempotent, NOT NO_EFFECT; a failed integrity check writes
nothing to the failing store.

Threat model: P3/P4 replaced by a capability matrix (axes: code write, trust-root
commit, checkpoint publish, evidence-dir write, provider key, OS exec); P3a (buggy)
split from P3b (adaptive/dishonest). Added adversaries: fabrication/curation insider,
rollback/truncation/fork, induced selective abort, supply-chain/environment (incl.
TOCTOU), provider drift, motivated honest-but-biased analyst (trust-root ordering must
be externally witnessed — local commit timestamps are forgeable), single-reviewer
failure (two-person review; reviewer re-derives pins from a clean clone), clock
adversary (witness timestamps), path/symlink tricks (O_EXCL|O_NOFOLLOW, fixed
filename forms), and arm-identity leakage (classifier excludes arm/run_id/spec; arms
joined only after classification).

§7 Execution boundary (revision): the guarded entrypoint refuses unless
(a) prereg frozen and schema/digest-validated; (b) trust root matches prereg digest,
schema version, pinned module hashes AND is a committed object resolved by the A1
channel; (c) evidence store passes the pre-run integrity check against the committed
checkpoint, having first settled recovery (idempotent), with ABORTED records written
for any unresolved PENDING/CAPTURED — so step-5 effects are ABORTED/QUARANTINE
records, not NO_EFFECT; (d) live calls authorized and budget/stopping preconditions
hold; (e) the independent verifier (A2) is populated/able to run before any report is
emitted. A crash at any point yields the corresponding ABORTED/QUARANTINE terminal —
never a partial valid experiment, and a failed integrity check writes nothing to the
failing store.
