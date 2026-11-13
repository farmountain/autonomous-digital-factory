# Phase B — integration assurance gate (offline) record

GO: verbatim directive "===》 authorised B Integration" (session message,
2026-11-13, before any implementation). Scope: OFFLINE end-to-end evidence-chain
assurance with synthetic executions. Does NOT authorize external deployment,
live planner execution, adoption, production policy modification, or autonomous
learning.

Delivered commits: d6ec8a4 (Task 1) + f93b210 (Task 2). Normative referents:
r3-architecture-v3.1.md V3.1-3 / V3.1-4; the B-Integration acceptance objectives
1-7 plus the added condition (independent verifier derives verdict from
underlying evidence + independently pinned trust material, never a producer PASS).

## What it does

`src/adf/integration/evgate.py`:

- `build_bundle(...)` drives a synthetic execution through the REAL persisted
  components: the immutable run-scoped raw store, a provider-signed receipt bound
  to CAPTURED meta, the real witness (PENDING before the run, TAIL after seal),
  the lifecycle (PENDING->CAPTURED->VERIFIED->SEALED), and a content-addressed
  image manifest. It returns a serializable Bundle of raw facts plus the stores.
- `verify(bundle, expected_trust_pin, known_request_ids=frozenset())` re-examines
  the bundle with NO producer PASS: it recomputes the raw digest from the stored
  bytes, re-derives receipt binding to request/model/completion, applies the
  replay guard over the independently-held request set, checks witness coverage
  of the seal, re-derives the lifecycle chain, and re-pins the image manifest
  against the independently-held trust pin. Returns per-requirement verdicts.

`tests/test_phase_b_integration.py` — 12 tests.

## Acceptance objectives — offline satisfaction

| Obj | Requirement | Satisfied by |
|---|---|---|
| 1 | End-to-end capture, request->receipt->raw->witness->sealed | test_o1 |
| 2 | Independent reconstruction, no producer summary | test_o2 (mutates bytes, keeps stored digest), test_verifier_does_not_consume_producer_pass |
| 3 | Reject correctly-structured but wrongly-signed receipt | test_o3 (forged sig fails independent gate) |
| 4 | Reject replay + receipt bound to different request/model/completion | test_o4_replayed, test_o4_receipt_bound_to_different |
| 5 | Reject image-manifest, runtime and trust-root tamper | test_o5_image_manifest_not_pinned, test_o5_runtime_tamper |
| 6 | Crash between capture/witness/verification/sealing | test_o6_crash_between_capture_and_seal, test_o6_verifier_rejects_crashed |
| 7 | Reproduce complete evidence digest from clean env | test_o7_clean_environment_reproduces |
| + | Verdict from underlying evidence + independently pinned trust material, not a producer PASS | verify() signature (only bundle + trust pin + known request ids); test_verifier_does_not_consume_producer_pass |

## Three-state gates

| Gate | State | Command |
|---|---|---|
| Artifact implemented | PASS | evgate.py + test file present |
| Component verified | PASS | pytest tests/test_phase_b_integration.py -q -> 12 passed; full suite 1063 passed |
| Runtime (live/deploy) verified | NOT TESTED | offline; no deploy authorized |

## Trust-boundary residuals (unchanged, preserved in the ledger)

- A valid receipt signature does not establish provider identity.
- A pinned runtime image does not establish host/kernel/admin integrity.
- Independent verifier code under the same admin trust boundary is not an
  independent trust authority.
- Provider-supported signing, independent witness hosting, protected Git hosting
  and deployment-grade runtime all remain EXTERNAL, NOT validated.

## Separation of authority

Live planner execution, candidate adoption, production policy modification:
NOT AUTHORIZED. Autonomous-learning claims: NOT DEMONSTRATED.
