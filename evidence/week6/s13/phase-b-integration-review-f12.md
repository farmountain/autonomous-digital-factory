# Phase B — B-Integration targeted re-review of O1 and O3 (VERDICT: RESOLVED)

GO: the commit fixing F1/F2 is re-reviewed per the AMEND verdict's "re-review the
two findings before calling the offline gate closed". Reviewed artifact: 4515df0
(single commit, source + tests). Scope: the two review findings ONLY (O1 witness
semantics, O3 receipt signature). No implementation added during this re-review;
R1/R2 are re-tested against the committed code.

Referents: evidence/week6/s13/phase-b-integration-review.md (AMEND, findings R1/R2,
fix scope F1/F2).

## Method

Both findings were re-attacked against the post-fix committed code with the same
single-variable probe technique as the original review. The re-review probe
(docs/evidence/reference/bint-rereview-probe.py, + -output.txt) is committed as
evidence; tests/phase-b-integration.py 14 tests re-run green at this SHA.

## F1 (O3) — receipt signature verified by the integration gate

Probe matrix (provider secret given to the verifier):

  valid receipt,   real TAIL     -> RECEIPT_SIGNED=True,  RECEIPT_BOUND=True,  WITNESSED=True,  ok=True
  forged receipt,  real TAIL     -> RECEIPT_SIGNED=False, RECEIPT_BOUND=True,  WITNESSED=True,  ok=False
  (no secret)                    -> RECEIPT_SIGNED=False (fail-closed)

The integration verifier now:
- requires the provider verification secret (independent parameter),
- calls the tested independent_verify_captured over the recomputed triple,
- NEVER sets RECEIPT_SIGNED=True without a successful cryptographic verification,
- fails closed when the secret is absent.

R1 CLOSED. O3 as exercised by evgate.verify() directly now rejects a
correctly-structured but wrongly-signed receipt (test_o3_forged_signature_
rejected_by_integration_verify), and the acceptance table attribution is honest
(the integration gate performs the check, not silently deferred to a component).

## F2 (O1) — witness TAIL bound to the recomputed chain anchor

Probe matrix:

  valid receipt, real TAIL       -> WITNESSED=True,  ok=True
  valid receipt, fabricated TAIL -> WITNESSED=False, ok=False
  witness empty                  -> WITNESSED=False, ok=False

The integration verifier now recomputes the lifecycle chain anchor from the raw
evidence records and requires at least one TAIL entry whose VALUE equals that
anchor. A producer-fabricated TAIL no longer satisfies the witness check.

R2 CLOSED. O1 now proves the sealed chain was anchored by a TAIL equal to the
recomputed anchor, not merely that a TAIL-tagged entry exists.

## Verdict

Both findings RESOLVED as of 4515df0.

- O1 (witness): PASS — real anchor accepted, fabricated/anchor-mismatch and empty
  witness rejected.
- O3 (receipt signature): PASS — valid signed receipt accepted, forged-signature
  receipt and missing-secret rejected at the integration layer.

The offline integration gate no longer over-claims either verdict. The 'no
producer PASS' guarantee is unchanged and stronger: signature and witness are now
both independently derived from bytes + separately-held trust material.

## Outstanding (unchanged, out of this re-review scope)

- I1 trust-material independence: supported by the API, not demonstrated by the
  harness (pin derived in tests from the same manifest constant). Recorded as a
  residual limitation, deferred by explicit decision.
- I2 clean-environment reproduction: O7 is same-process determinism, not an
  isolated clean env. Residual limitation, deferred by explicit decision.

Both remain deliberate, bounded residuals; neither blocks the offline O1/O3
closure. They should be revisited before any external-deployment stage.

## Scope statement

This resolves the AMEND within the OFFLINE gate scope. It is NOT authorization for
external deployment or live experiments. External operational trust — provider
identity, independent witness hosting, protected Git hosting, deployment-grade
runtime, clean-admin verification — remains NOT ESTABLISHED and requires its own
GO.
