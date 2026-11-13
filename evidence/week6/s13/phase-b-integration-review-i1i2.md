# Phase B — B-Integration I1/I2 independent assurance review (VERDICT)

GO: verbatim directive "===> next on narrowly scoped independent review of l1 and
l2" (session message 2026-11-13, after F1/F2 RESOLVED). Scope: ONLY the two open
residual limitations — I1 (trust-material independence) and I2 (clean-environment
reproduction). This is a REVIEW; no product or test code was changed.

Reviewed artifact: HEAD 16e8ceb, CI 43347245064. Referents:
evidence/week6/s13/phase-b-integration-review.md (AMEND) and
phase-b-integration-review-f12.md (O1/O3 RESOLVED; I1/I2 deferred).

## Method

Both claims were re-derived at the committed SHA. The gate re-ran green
(14 passed). Probe scripts (docs/evidence/reference/bint-i1i2-review.py +
-output.txt) attack exactly the two residual claims; no source change.

## I1 — trust-material independence

The API is sound: evgate.verify(bundle, expected_trust_pin, ...,
provider_secret=..., known_request_ids=...) accepts ALL trust material as
SEPARATE parameters external to the bundle, and verify() reads no env/config/
global state. A producer cannot inject trust material through the bundle.

Finding: the HARNESS does not exercise that independence. The happy-path tests
derive expected_trust_pin from the SAME manifest dict the producer passes to
build_bundle, and provider_secret is the same SECRET constant both the producer's
receipt issuance and the verifier consume. Independence is therefore ASSUMED (the
API would reject a mismatched pin — proven by the existing wrong_pin test — but
the correctness path never proves the pin was NOT derived from the producer's own
manifest data).

Status: DESIGN OK, DEMONSTRATION MISSING (harness-level, not a product defect).
To close: supply the expected pin from a separately-controlled fixture (e.g. a
trust-root object or independently-pinned constant that the producer's manifest
is checked AGAINST, never derived from it), and the secret from a source the
producer's issuance path does not share.

## I2 — clean-environment reproduction

O7 (test_o7_clean_environment_reproduces_identical_bundle_and_digest) calls
build_bundle TWICE IN THE SAME PROCESS and compares. It inherits the interpreter,
sys.path, PYTHONPATH and every vendored dependency of the producer session.

Finding: this proves the builder is DETERMINISTIC under identical inputs; it does
not prove reproduction in a genuinely isolated environment. A subprocess probe
confirmed the identical digests are produced by a process inheriting the producer
PYTHONPATH — no isolation was exercised.

Status: DETERMINISM ONLY (harness-level, not a product defect). To close: run the
reproduction in a fresh subprocess with -I (isolated), a pinned empty/vendored
PYTHONPATH and no inherited producer state, and assert identical digests + verdicts
there.

## Verdict

I1: OPEN (residual) — API supports independence; the harness does not demonstrate
it. Not a verifier defect.
I2: OPEN (residual) — O7 demonstrates determinism, not environment isolation. Not
a verifier defect.

Neither blocks the offline gate's correctness, and neither was authored as a
claim of isolation. Both are bounded harness gaps with a precise closing recipe.

## Separation of scope

This resolves neither I1 nor I2 — both require harness changes (a separately-
controlled trust fixture for I1; an isolated subprocess reproduction for I2),
which are NOT authorized by this review and must not be conflated with it.
External operational trust (provider identity/key provenance, independently-hosted
witness, protected Git hosting, deployment runtime, clean-admin verification)
remains NOT ESTABLISHED. This verdict authorizes no deployment or live experiment;
it is limited to the OFFLINE scope.
