# Week 6 · S13-R2 follow-up — independent architecture review verdict (Claude)

Status: Phase-0 architecture review evidence · READ-ONLY · reviewer: Claude
(Anthropic, authenticated claude.ai session), distinct from implementer. This review
approves/amends the DESIGN only; it authorizes no implementation and no live calls.

## Verdict

AMEND (not APPROVE, not REJECT). The architecture has the right shape (external
trust root, lifecycle states, evidence-derived evaluation, typed claims, execution
boundary), but as written none of the three target defects (A evidence integrity,
B experiment validity, C governance-as-invariant) is fully closed, and several stated
guarantees are stronger than the mechanisms support. A re-review of the amended design
should be able to turn on items 1-10 alone. Approval for implementation and live
calls is explicitly withheld.

## Why AMEND (reviewer's framing)

- A not closed: the trust root's independence rests on an unspecified out-of-band
  channel; the checkpoint is a moving value committed by someone the cadence never
  reconciles; the "independent verifier" is named but never designed; the §5 guard is
  the runner verifying itself.
- B not closed: INCONCLUSIVE is handled per row, not per claim/experiment; S12 raw
  bytes have no authenticated provenance, so anything derived from them stays
  provisional; the rubric was written by people who have seen the S12 labels.
- C not closed: enforcement lives inside the runner process; claims are checked to be
  well-formed, not to be true.
- The P3 guarantee is overclaimed: fabricated/curated runs and suffix-truncation after
  the last checkpoint are not detected.
- The document was truncated and §5's "NO_EFFECT" cannot hold at step 5 because
  recovery writes ABORTED records.

## Blocking amendments (verbatim, condensed)

1. [§1, Threat model] Specify the trust channel: human passes the commit SHA at launch
   via argv/env (never from a writable file); resolve with `git rev-parse <sha>^{commit}`
   (not ref name), with --no-replace-objects and alternates/GIT_DIR ignored; verify
   signed tags against a keyring outside the runner's write scope; hand over a SHA-256
   of the trust-root blob so git SHA-1 is not the sole binding; define "no commit
   authority" as an OS property (read-only code+trust-root mount, write only to the
   evidence dir).
2. [new §6] Design the independent verifier: separate code pinned at the human-held
   SHA, run by reviewer/CI in a clean checkout against copies of store, trust root,
   checkpoint; shares no helpers with the store or is a differential implementation;
   restate the P3 guarantee as detection by this verifier; demote the §5 guard to a
   P1/P2 safeguard.
3. [§1,§2] Checkpoint cadence and external witness: runner holds a push-only
   checkpoint-publish capability to an append-only ref namespace (no force/delete) or
   a reviewer-held log; publish the PENDING head before the call and the tail after
   each seal; the trust root pre-declares the unit schedule and expected counts so
   suffix deletion shows as a shortfall.
4. [§2] One chain for every lifecycle record: chain PENDING, CAPTURED, VERIFIED,
   SEALED, ABORTED, RECOVERY; declare the WAL's source-of-truth relationship; add a
   legal-transition table; add torn-tail rule (strict prefix after last fsynced record
   → deterministic logged truncation; mid-file corruption stays FAIL); orphan raw →
   quarantined under ABORTED, never adopted; recovered rows get recovered=true and
   UNKNOWN latency; ENOSPC-while-writing-ABORTED handling; idempotent logged recovery.
5. [§2,§3] unit_id / attempt_no and intention-to-treat: prereg enumerates units and
   commits the arm-assignment seed; at most one non-ABORTED terminal per unit;
   ABORTED/INCONCLUSIVE stay in denominators; an abort-rate threshold makes the
   experiment INVALID; replacement policy preregistered or none.
6. [§3,§4] Experiment-level abandon rule: preregistered INCONCLUSIVE-coverage
   thresholds per arm and a differential check (unequal INCONCLUSIVE rates across arms
   is itself a bias); UNKNOWN stop_reason caps completeness-dependent labels at
   INCONCLUSIVE; a plan-shaped prefix of truncated output must not classify as valid;
   claim denominators are all prereg units with coverage shown.
7. [§3, Phase C] S12 evidence class: authenticate S12 raw against ledger digests from
   a pre-S13 commit where one exists; label LEGACY/EXPLORATORY, excluded from
   confirmatory gates; claim.evidence_class equals the weakest cited row; freeze the
   rubric in the committed trust root before Phase C (a rubric change after seeing C
   voids C); validate the rubric on a synthetic ground-truth corpus, not on S12.
8. [§4,§5] Claims recomputed not asserted: numerator/denominator must equal a recount
   from SEALED rows; the approval record is a chained digest of canonical claim,
   chain anchor and prereg digest; the emitter renders only from the approved record
   (sole write access, or the verifier rejects any report lacking a valid approval);
   every gate reported (PASS/FAIL/INCONCLUSIVE) with no free-text path; harden typing
   (reject bool, require denominator ≥ 1, cross-multiply thresholds, frozen immutable
   objects, enumerate or regex-check string fields).
9. [§1,§5] Widen the pin set and close load-time gaps: pin parsers, plan grammar,
   prereg schema, price table, verifier, dependency lockfile, interpreter and git
   versions; hash bytes actually loaded (read, hash, then exec) or run from a
   read-only content-addressed image; disable user-site, .pth, sitecustomize,
   PYTHONPATH; record model snapshot id and provider request-id in meta; pin the
   allowed model ids.
10. [Residuals, M1] Promote provider-usage reconciliation to the provenance control:
    dedicated API key; reconcile provider-side request count and usage against the
    PENDING count; if not done, state the residual: raw bytes are authenticated as
    unmodified since capture, not as provider-produced.

## Required (also blocking)

- [§1] Nonce/timebound semantics: separate the run-authorization window from
  verification validity (must not expire); don't enforce expiry against the runner's
  wall clock; witness nonce consumption or drop the nonce.
- [Blocker→proof] Run adversarial tests at P3 capability: forged local commit/ref,
  refs/replace, snapshot rollback, suffix truncation, forked store, monkeypatched
  guard; kill -9 and fault injection at every fsync boundary; a fabricated-raw-with-
  valid-chain case documented as undetectable without #10.
- [§5] Repair the truncated text; define refusal semantics per step (recovery has
  effects, so idempotent, not NO_EFFECT; a failed integrity check writes nothing to
  the failing store).
- [Phase plan] Add A0 (trust-root ceremony dry run + witness setup); a P3-capability
  red-team pass; explicit ordering of rubric pin before Phase C; a statement that
  design approval is not authorization for implementation or live calls.
- [Threat model] Replace P3/P4 with a capability matrix (axes: code write, trust-root
  commit, checkpoint publish, evidence-dir write, provider key, OS exec); split P3a
  (buggy) from P3b (adaptive and dishonest).

## Threats/adversaries to add (missing)

Fabrication/curation insider (#10); rollback/truncation/fork (#3); induced or
selective abort (fail-closed makes DoS trivial, correlated aborts bias results) (#5);
supply-chain/environment + TOCTOU (#9); provider drift behind an alias (#9); motivated
(honest-but-biased) analyst (forking, rubric tuning after S12, optional stopping,
outcome switching) — trust-root-before-first-PENDING ordering must be externally
witnessed; reviewer failure (two-person review; reviewer re-derives pins from a clean
clone, not runner output); clock adversary (use the witness's timestamps); path/symlink
tricks (validate filenames to fixed hex/enumerated form; O_EXCL|O_NOFOLLOW);
arm-identity leakage into the evaluator (classifier excludes arm/run_id/spec; join
arms only after classification).

## State

Design approval: NOT APPROVED (AMEND). Implementation: NOT started. This verdict
documents the amendment set; the design has been revised accordingly (see
r3-architecture.md Revision 2). A re-review of the amended design is required before
any implementation. Human reviewer sign-off remains separately mandatory. S13 live
execution and all authorization-bound statuses unchanged (NOT AUTHORIZED).
