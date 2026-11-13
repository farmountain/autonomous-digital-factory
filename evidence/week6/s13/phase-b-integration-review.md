# Phase B — B-Integration independent assurance review (VERDICT: AMEND)

GO: verbatim directive "===> autthorize B integration independent assurance review"
(session message 2026-11-13, before the review). Scope: focused adversarial review
of the committed B-Integration gate ONLY; no implementation, no external
deployment. Reviewed artifact: HEAD f124922, CI run 43345251432.

Normative contract: the user's five review areas (trust-material independence,
witness semantics, receipt semantics, crash/recovery, clean-env independence) plus
the standing acceptance condition (independent verifier derives its verdict from
underlying evidence + independently pinned trust material, never a producer PASS).

## Method

Every claim was re-derived at the committed SHA. The suite was re-run
(12 passed) and each review area was attacked with a SINGLE-VARIABLE adversarial
probe built from a fully-consistent reference bundle (run_id == unit-id ==
request_id) so that exactly one property differed. Probe scripts and their exact
output, committed as evidence: docs/evidence/reference/bint-review-isolated.py
(+ -output.txt) and docs/evidence/reference/bint-review-probes.py. No product or
test code was modified during the review.

## Findings

R1 — RECEIPT_SIGNED is decoration at the integration layer [REAL].
  A provider receipt with a forged signature ("0"*64, correct shape, correct
  request/model/completion binding) yields RECEIPT_SIGNED=True and ok=True from
  evgate.verify(), while the component gate independent_verify_captured correctly
  returns valid=False. evgate.verify() sets RECEIPT_SIGNED=True whenever a receipt
  dict is present (it never verifies the HMAC, and it never calls the component
  gate). A check that cannot fail is decoration: O3 as measured by the integration
  gate is weaker than the claim. The signature IS enforced, but only by the
  component gate, not by the integration verifier that the objective names.

R2 — WITNESSED confirms only PRESENCE of a TAIL, not its binding [REAL].
  A bundle whose witness list ends in an arbitrary fabricated TAIL
  ({"tag":"TAIL","value":"ARBITRARY_FALSE_ANCHOR"}) passes WITNESSED=True, ok=True.
  The check verifies bool(tails) against the PRODUCER-SUPPLIED bundle.witness; it
  does not require the TAIL value to equal the lifecycle anchor, nor ordering/
  completeness. Only the all-empty witness case (Witnessed=False) fails. So the
  witness as measured proves a seal-entry exists, not that the seal was observed
  by an independent holder — answering the review question: it is the weaker
  reading.

I1 — Trust-material independence is SUPPORTED but not DEMONSTRATED by the harness.
  evgate.verify() correctly takes expected_trust_pin and known_request_ids as
  SEPARATE arguments external to the bundle — the architecture is sound. However
  the test harness derives expected_trust_pin from the SAME IMAGE module constant
  the producer passes to build_bundle, so the tests do not prove that an
  independently-held pin is the binding trust material. If the caller derives the
  pin from the producer's own manifest, replay/pin resistance is not independent.

I2 — Clean-environment independence is a determinism check, not isolation.
  test_o7 re-runs build_bundle TWICE IN THE SAME PROCESS. Reproduction inherits the
  producer's sys.path, PYTHONPATH and installed vendor deps; it proves the builder
  is deterministic but does not demonstrate an independently isolated clean
  environment. A subprocess probe confirmed the same interpreter sells identical
  digests with inherited deps.

OK — Crash/recovery behaviour holds as claimed [no defect].
  test_o6 (real DurablePaLog torn write -> ABORTED, no phantom SEALED) and the
  verifier's rejection of a bundle that never reaches SEAL reproduce correctly.
  The folded-SEALED-but-sealed-via-fabricated-TAIL case is exactly R2, not a
  separate crash flaw.

## Verdict

AMEND.

The architecture satisfies the standing acceptance condition structurally: verify()
derives its verdict from underlying bytes, the receipt binding, the
independently-supplied trust pin + known-request set, and the lifecycle chain — it
never consumes a producer PASS. Objectives O2, O4, O5, O6, O7 pass as claimed.

But two independence assumptions the review was specifically commissioned to test
did NOT survive adversarial scrutiny, and both are wrong verdict labels over
acceptance objectives:

  R1 (affects O3): the integration verifier labels a receipt RECEIPT_SIGNED=True
     even when its signature is forged and does not verify. test_o3 passes only
     because it calls the COMPONENT gate (independent_verify_captured), not
     evgate.verify(). The acceptance table attributes O3 to test_o3 as if the
     integration gate enforced it; it does not. A forged-signature receipt passes.

  R2 (affects O1): the integration verifier's WITNESSED check confirms only that
     SOME TAIL-tagged entry exists in the producer-supplied list. An arbitrary
     fabricated TAIL value passes; the TAIL is not bound to the recomputed chain
     anchor, and ordering/completeness are not checked. This is exactly the "proves
     a seal-entry exists, not that a seal was observed" over-read the review
     question asked about.

These are bounded, non-structural, both locally fixable, and neither is a
fundamental trust-boundary invalidation (so not NO-GO). But they are defects that
require correction and retesting of O1/O3 before the offline gate is fully closed,
and the acceptance table must be corrected so it does not attribute component-gate
strength to the integration gate. That is AMEND by the review contract.

## Required corrections (fix scope)

  F1 (R1): evgate.verify() must not mark an absent/unverifiable signature as
     RECEIPT_SIGNED. Either (a) accept the provider secret or an independent
     signature verifier and verify the HMAC over the recomputed triple, or (b)
     re-grade a present-but-unverified receipt (e.g. "SIGNATURE_NOT_VERIFIED") and
     correct O3's mapping so signature rejection is explicitly attributed to the
     component gate. After the fix, add a test that a forged-signature receipt is
     NOT ok at the integration layer.
  F2 (R2): require bundle.witness's AT LEAST ONE TAIL entry's value to equal the
     recomputed lifecycle chain anchor (and require the PENDING entries the chain
     declares), so an arbitrary forged TAIL cannot satisfy WITNESSED. Add a test
     that a fabricated TAIL fails.

## Harness-level residuals (scoping notes, not defects)

  I1: expected_trust_pin in tests is derived from the same IMAGE constant the
     producer passes; the API accepts an independent pin, but the harness does not
     demonstrate independence. Record as a limitation.
  I2: test_o7 is a same-process determinism check, not an isolated clean
     environment; it inherits sys.path/PYTHONPATH/vendor deps. Record as a
     limitation.
  OK: crash/recovery behaviour (real DurablePaLog -> ABORTED, verifier rejects
     never-sealed) reproduces correctly; no separate crash defect.

## Post-fix re-review & scope

After F1/F2 are implemented and the corrected O1/O3 tests pass, re-review the two
findings before calling the offline gate closed. This verdict is limited to the
OFFLINE gate and is NOT authorization for external deployment or live experiments.
Provider identity, witness hosting, protected Git hosting, deployment-grade runtime
and clean-admin verification all remain NOT ESTABLISHED, and this review does not
grant them.

## Boundary statement

Not NO-GO (the trust-boundary assumptions are structurally sound; the defects are
two over-claiming verdict labels, bounded and locally fixable). Not PASS (two of
the commissioned independence assumptions failed the probes). AMEND is the honest
verdict: correction + retesting of O1/O3 before closure.
