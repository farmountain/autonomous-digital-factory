# Week 6 · S13-R2 follow-up — final Claude design re-review (APPROVE-WITH-CONDITIONS)

Status: final amendment-only re-review evidence · READ-ONLY · reviewer: Claude
(Anthropic, authenticated claude.ai session), distinct from implementer. This covers
the DESIGN ONLY and authorizes no implementation and no live calls.

## Overall verdict

APPROVE-WITH-CONDITIONS (design only). The trust structure is now coherent; none of
the ten blocking amendments is UNRESOLVED. Three are PARTIALLY RESOLVED, one of them
because Revision 2 contains a new internal contradiction. Implementation and live
calls are not approved.

## Scorecard (verbatim)

| Item | Status |
|---|---|
| A1 trust channel | RESOLVED |
| A2 independent verifier | PARTIALLY RESOLVED |
| A3 checkpoint cadence / witness | RESOLVED |
| A4 single chain, transitions, torn tail | PARTIALLY RESOLVED |
| A5 units, attempts, intention-to-treat | RESOLVED |
| A6 experiment-level abandon rule | RESOLVED |
| A7 S12 evidence class, rubric freeze | PARTIALLY RESOLVED |
| A8 claims recomputed, emitter exclusivity | RESOLVED |
| A9 pin set, load-time gaps | RESOLVED |
| A10 provider reconciliation | RESOLVED, as a bounded claim |
| Required (i) nonce/timebound | RESOLVED |
| Required (ii) P3-capability tests | RESOLVED |
| Required (iii) §7 refusal semantics | PARTIALLY RESOLVED |
| Required capability matrix, P3a/P3b | PARTIALLY RESOLVED |
| Required phase plan (A0, red team, rubric-before-C, non-authorization) | RESOLVED |

Partially-resolved reasons (condensed, faithful):
- A2: adoption "adds/declares" the independent verifier, but no verifier DESIGN
  artifact (contract) is in the text.
- A4: single chain / transition table / WAL relationship / torn-tail rule are named
  but not fully specified in the document.
- A7: contamination is closed for confirmatory claims PROVIDED the corpus-ordering
  condition (synthetic-corpus freeze before Phase C) is met; the rubric's provenance
  still carries the fact that its authors saw S12 labels - fenced, not removed.
- Required (iii): §7(c) requires the store to pass the integrity check "having first
  settled recovery", while recovery writes ABORTED records — so the store is written
  before its integrity is verified; if the check then fails, the design's own sentence
  "a failed integrity check writes nothing to the failing store" is violated. Required
  order: read-only verification of the existing prefix against the witness, THEN
  recovery, THEN re-verification. Also resolve the SEAL-versus-ABORT recovery rule
  (§2 CAPTURED-unsealed "re-VERIFIED then SEALED or ABORTED" vs §7(c) "ABORTED").
- Capability matrix: ten adversaries present and P3a/P3b split, but only axes are
  named; no adversary x capability x expected-detector x residual table exists, and
  the base P3/P4 text remains.

## Five challenge checks (verbatim condensed)

- Trust root anchored: YES at design level (A1 channel + "never regenerated from the
  working tree"), dependent on A0 OS confinement and trust-root-before-first-PENDING
  being externally witnessed.
- Store detection table: mid-chain deletion YES (single chain over all lifecycle
  records); rollback YES (if the witness is genuinely append-only); fork YES (one
  witnessed tail + writer lock); suffix truncation YES against declared schedule and
  counts (seal-to-publish window stays open until publish-at-CAPTURED is adopted);
  selective abort BOUNDED by the abort threshold and differential check, not
  prevented; fabricated well-formed records NO, only via A10.
- S12 contamination: closed for confirmatory claims provided the A7 corpus-ordering
  condition; fenced (LEGACY class, exclusion from gates, pin-before-C, synthetic
  validation), not removed from the rubric's provenance.
- Recovery: idempotent and not NO_EFFECT as stated; no-reuse of run_id asserted but
  the random-nonce mechanism is not verifiable (see A5); §7(c) ordering defect open.
- Claims: recomputed from sealed rows, no free-text path, mandatory checkpoint —
  closed only once the verifier independently recounts (A8 conditions).

## Defect classes and the P3 guarantee

- A evidence integrity: closed at design level, subject to the listed conditions.
- B experiment validity: closed at design level (A7 corpus ordering and A6 breach
  consequence remain).
- C governance as invariant: closed only if the §6 verifier contract exists; today
  "enforcement outside the runner" rests on one paragraph, live-call authorization
  (§7(d)) is still in-process, and only the verifier's post-hoc detection backs it.

P3 guarantee: the base "Boundary guarantees" text still carries the overclaim. It must
be replaced, for example, with: "A runner holding code-write and evidence-dir-write
capability, but NOT trust-root-commit, witness-publish, or provider-key capability,
that alters, deletes, reorders, rolls back or re-pins recorded evidence, or emits an
unapproved report, will be detected (FAIL) by the independent verifier run from a clean
checkout against the witness. This does NOT cover fabricated well-formed records
(requires A10), abort-based selection within the preregistered thresholds, a
compromised witness or trust-root ceremony, or rubric validity."

## Verdict rationale (verbatim)

Not plain APPROVE because A2, A4 and §7(c) are load-bearing and incomplete, and the
document is unconsolidated. Not AMEND because the remaining gaps are missing
specification artifacts and ordering fixes, not redirection of the architecture.

## Conditions

Gate 1 — evidenced before any Phase A code, into one consolidated, hash-pinned
normative design (v3), checked by the human reviewer against this list; re-review only
if the §6 contract or the transition table changes the trust structure:
1. Consolidation: delete superseded text (git show, "NO_EFFECT", P3/P4, the old
   guarantee), fix numbering (§5→§7, create §6), repair corrupted passages, hash-pin.
2. §6 verifier contract: check list, input provenance, independent claim recount,
   independently implemented canonicalization with shared test vectors, fail-closed
   output.
3. Store spec: record framing, transition table, WAL relationship, torn-tail rule
   bounded by the witness tail, ENOSPC mechanism, run_id derivation.
4. §7 ordering: read-only verify, then recover, then re-verify; SEAL-versus-ABORT
   recovery rule.
5. Capability matrix instantiated with a detector and residual per row.
6. Prereg re-freeze: A3/A5/A6 units, assignment seed, schedule and expected counts,
   abort and INCONCLUSIVE thresholds, differential rule, replacement policy, allowed
   models into the prereg; bump prereg version; freeze order: prereg, then trust-root
   ceremony, then witness, then first PENDING.
7. Rubric ordering: freeze+witness the synthetic corpus, validate rubric, pin it,
   then run Phase C; define the evidence-class enum and the completeness-dependent
   labels.
8. A0 outputs: witness choice + enforcement authority, publisher privilege
   separation, the A10 feasibility result, a successful ceremony dry run.

Gate 2 — must hold at implementation time:
- Publish the checkpoint head at CAPTURED, before evaluation is visible to the runner.
- No retry after CAPTURED.
- Emitter exclusivity and verifier rejection together.
- Integer-rational typing for cost and latency claims.
- The A10 residual statement appears verbatim in every report unless reconciliation
  is established.
- The verifier is validated by a seeded-fault corpus; adversarial tests run from a
  clean checkout with a named detector per case.
- Two-person review; reviewer re-derives pins from a clean clone.
- Witness timestamps for all ordering claims.
- Trust-root schema enumerates the full pin set, with a content-addressed read-only
  image and a hashed lockfile.
- Human reviewer sign-off before any separately authorized live experiment.

## Status

Design approval (by this review): APPROVE-WITH-CONDITIONS (design only). Implementation
and live calls are NOT approved by this review. Awaiting the user's reconciliation gate
(consolidate into v3, human sign-off) before any Phase A code. All authorization-bound
statuses unchanged.
