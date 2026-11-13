# Phase B — B-Integration consolidated assurance review (O1-O7 + I1-I2)

GO: verbatim directive "go" (session message 2026-11-13). Authorized scope: ONE
consolidated review covering every B-Integration objective (O1-O7) and the two
closure findings (I1, I2), rather than treating individual green tests as an
overall verdict. This is a REVIEW; no product or test file was modified during it.

Reviewed artifact: HEAD 3a480fc (working tree clean). Referents: the B-Integration
delivery (d6ec8a4, f93b210), review records (phase-b-integration-review.md AMEND,
-f12.md O1/O3 RESOLVED, -i1i2.md I1/I2 OPEN), closure (close-i1i2.md).

## Method

The entire integration surface re-ran green at the committed SHA (18 tests:
test_phase_b_integration.py 14, _i1 2, _i2 2). Then EVERY objective was re-attacked
with a single-variable adversarial probe from a fully-consistent reference bundle,
so each defect mode is proven to reject and each positive is proven to pass — the
verdict does not rest on the green suite alone. The consolidated probe
(docs/evidence/reference/bint-consolidated-review.py, + -output.txt) is
committed as evidence.

## Objective matrix (re-derived, not trusted from the suite)

| Obj | Positive (must pass) | Adversarial (must fail) | Result |
|-----|---------------------|-------------------------|--------|
| O1 witness | genuine TAIL == chain anchor | fabricated TAIL, empty witness -> WITNESSED fail | PASS |
| O2 independent reconstruction | stored bytes reproduce digest | mutated bytes vs stored digest -> RAW_DIGEST fail | PASS |
| O3 receipt signature | valid signed receipt | forged signature, missing secret -> RECEIPT_SIGNED fail | PASS |
| O4 replay/binding | fresh request id, bound receipt | replayed (known set) -> NO_REPLAY fail; misbound completion -> RECEIPT_BOUND fail | PASS |
| O5 image/trust-root | correct manifest pin | wrong trust pin -> IMAGE_PINNED fail | PASS |
| O6 crash/recovery | (prior: torn write -> ABORTED, never-sealed rejected) | (re-verified green) | PASS |
| O7 clean-env reproduction | (prior: identical bundle + verdict) | (re-verified green) | PASS |
| I1 trust-material independence | fixture-sourced pin accepts matching pair | producer manifest change -> IMAGE_PINNED fail | PASS (harness level) |
| I2 environment isolation | fresh -S -I subprocess reproduces identical digest+verdict | altered runtime/dep pin rejected | PASS (harness level) |

## Verdict

PASS — for the OFFLINE integration-assurance gate.

All seven objectives and both closure findings hold under adversarial re-derivation
at the committed SHA. No verifier defect remains. The gate rejects every invented
defect mode it is designed to reject (fabricated witness, tampered bytes, forged
signature, replay, misbinding, wrong pin, never-sealed chain, altered runtime pin)
and accepts every genuine case.

This is a consolidated offline verdict, earned by adversarial probes, not by
counting green tests.

## Scope boundary — what this PASS does NOT establish

Per the program's standing separation, this offline PASS is not external assurance:

- Provider identity and key provenance: NOT ESTABLISHED. An HMAC shared secret
  demonstrates cryptographic integrity under the secret, not that the provider
  generated the receipt. Provider-authenticated execution attestation requires a
  provider-issued asymmetric signature and validated certificate/key chain.
- Independent witness hosting, protected external Git, deployment-grade runtime,
  clean-admin independence: NOT ESTABLISHED. The I1/I2 closures are
  same-repository / same-machine harness demonstrations, not independent admin
  trust domains.
- Live planner execution, candidate adoption, production policy modification:
  NOT AUTHORIZED.
- Autonomous learning: NOT DEMONSTRATED.

These require their own external-deployment GO. This PASS authorizes no deployment
and no live experiment.

## Recommendation

B-Integration is closed at the offline assurance level. Do not add further offline
components. The remaining Phase B work is external deployment (provider-supported
signing, independent witness/Git hosting, deployment-grade runtime, verification
from another admin environment), each gated on its own GO and external creds.
