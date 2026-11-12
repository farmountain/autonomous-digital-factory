# Week 6 · S13-R2 follow-up — Grok independent architecture challenges (reconciliation input)

Status: Grok read-only architecture challenge · AI reviewer: Grok (xAI). Three
captured responses are preserved verbatim under `evidence/week6/s13/grok/`. This file
is the reconciliation cover comparing Grok with Claude's final review.

## Sources

- `evidence/week6/s13/grok/review-1-target-c6c01dd.md` — Grok, per-amendment challenge
  of Revision 2 at c6c01dd (falsification stance).
- `evidence/week6/s13/grok/review-2-target-c6c01dd.md` — Grok, per-amendment challenge
  of Revision 2 at c6c01dd (falsification stance).
- `evidence/week6/s13/grok/review-3-target-8e8a28d6.md` — Grok, ten-point challenge
  against the latest normative text (8e8a28d6) and Claude's condensed final review.
- Claude final design re-review: `evidence/week6/s13/review-claude-r3-architecture-final.md`
  (APPROVE-WITH-CONDITIONS, design only).
- Gemini: challenge brief preserved; response not obtained (no inference either way).

## Grok verdict (all three responses)

AMEND (design only). The design improved substantially — real advances A10 bounding
(provider-produced vs unmodified-since-capture), intention-to-treat, pin widening, the
in-process guard demotion, and the P3 guarantee narrowed to detection-by-verifier. But
three structural holes remain that Claude's APPROVE-WITH-CONDITIONS under-weights:

1. §7 recovery-before-integrity ordering bug — still present: recovery writes
   ABORTED/QUARANTINE into the store before the read-only integrity check that would
   reject it, contradicting "a failed integrity check writes nothing to the failing
   store". Required order: read-only verify -> recover (only on a verified store) ->
   re-verify.
2. Independent verifier has no published contract and no FORCED differential
   implementation — "outside the runner's trust boundary" is not mechanically true;
   a shared-helper or shared-lockfile bug collapses the detection claim.
3. The capability matrix has axes but no rows, and several normative specs (legal
   transition table, WAL-to-chain mapping, recount algorithm, load-path pin) remain
   incomplete — so detection claims are not fully falsifiable.

Additional Grok challenges (across the three): A3 checkpoint withholding + suffix
fabrication after the last published tail (count-matching fabricated suffix) under a
can-only-push witness; A5/A6 selective-abort / differential-INCONCLUSIVE below a
numeric threshold producing bias while the chain stays formally valid; A9 TOCTOU
between hash and exec plus native-code / sitecustomize / GIT_OBJECT_DIRECTORY
load-path bypasses; A7 S12 contamination not closed unless rubric + synthetic-corpus
freeze precedes ANY S12 access (procedural control, not yet mechanical); A8 recount
not a hard truth re-derivation unless the verifier independently re-executes it and
its digest is bound into the approval.

## Falsifiable gating tests Grok requires before implementation (all three agree)

- Read-only integrity check before any recovery write; runner writes nothing to a
  failing store.
- Differential-verifier test: a store valid under a shared helper but invalid under a
  second independent parser must FAIL.
- Full capability-matrix rows (every non-empty subset of the six axes with
  in-scope / residual / detector cell), two-person-reviewed.
- kill -9 / fault-injection corpus at every fsync boundary -> only ABORTED or
  strict-prefix truncation, exactly one terminal per unit.
- Rubric + synthetic corpus pinned BEFORE any S12 raw access; later change voids C.
- A1 blob-hash mismatch refuse, no PENDING; A3 published-ref-rewritten -> shortfall ->
  INVALID; A8 altered-raw-after-recount -> approval digest FAIL; A10 disabled +
  locally-fabricated raw -> explicit residual, never "provider-produced".

## Reconciliation (Grok vs Claude)

| Dimension | Claude (final) | Grok (all three) |
|---|---|---|
| Verdict | APPROVE-WITH-CONDITIONS (design only) | AMEND (design only) |
| §7 recovery ordering | PARTIALLY RESOLVED (new defect) | UNRESOLVED — blocks implementation-readiness |
| Independent verifier contract | PARTIALLY (no contract in text) | PARTIALLY/UNRESOLVED — not mechanically outside boundary |
| Capability matrix rows | PARTIALLY (axes only) | PARTIALLY — requires full rows + two-person review |
| A10 provider provenance | RESOLVED (bounded) | RESOLVED (bounded) |
| A5/A6 abort & INCONCLUSIVE | RESOLVED | PARTIALLY — needs numeric differential, selective-abort bias test |
| A9 runtime pinning | RESOLVED | PARTIALLY — TOCTOU + native/sitecustomize load-path not closed |
| Implementation readiness | Not until Gate1/Gate2 (v3) | Not until v3 closes ordering/verifier/matrix/specs |

Both reviewers agree: (a) no implementation and no live calls are approved; (b) a
consolidated, hash-pinned v3 design is the next required artifact; (c) the §7
recovery-ordering defect must be fixed; (d) the verifier contract must exist; (e) the
human reviewer signs off separately. Grok is strictly harder: it requires
numerics + differential + forced differential-verifier + mechanical load-path closure
before treating the design as implementation-ready.

## Status

Reconciliation input complete. v3 consolidation is NOT authorized; Phase A
implementation NOT authorized; live calls BLOCKED; human sign-off PENDING. Bring both
reviews to the user's design gate; only the user's explicit approval authorizes v3
consolidation and later Phase A.
