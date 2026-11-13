# Phase B — B-Integration assurance closure I1 + I2 (tests only)

GO: verbatim directive "authorise for the next" (session message 2026-11-13). The
authorized next work package was, per the preceding assessment, the narrow
B-Integration Assurance Closure — I1 + I2 only. Purpose: strengthen EVIDENCE, not
accumulate implementation. No verifier architecture was modified; no defect
surfaced; the work is test-only.

Reviewed: verified at HEAD 3ce0875. Referents: phase-b-integration-review-i1i2.md
(both OPEN), the user's prescribed I1 sequence and I2 conditions.

## I1 — trust-material independence (CLOSED at harness level)

verify() always accepted expected_trust_pin / provider_secret / known_request_ids
as external parameters, but the harness derived the pin from the same manifest
dict the producer passes and reused the same SECRET. Cap proof that independence
is exercised (not merely supported).

Closure test_phase_b_integration_i1.py:
- _TrustFixture separately OWNS the pinned image manifest and the verification
  secret. The producer path (build_bundle) does not own them.
- Sequence per review: fixture pin -> build producer bundle -> verify against the
  fixture's pin+secret (accepts the matching pair) -> producer changes its
  manifest -> verification against the UNCHANGED trust pin fails IMAGE_PINNED.

Qualification (recorded in the test docstring): a fixture inside the same repo
demonstrates separation WITHIN the test harness, not an independent administrative
trust domain. The stronger claim remains external-deployment assurance only.

## I2 — environment isolation (CLOSED at harness level)

O7 built the bundle twice in the same process (determinism). This closure runs a
genuinely isolated reproduction.

Closure test_phase_b_integration_i2.py:
- spawns `python -S -I` (no site, isolated) with a STRIPPED environment
  (PATH=/usr/bin:/bin, HOME=/tmp; no PYTHONPATH, no user-site) and an explicit
  pinned src + site-packages path. The editable-install .pth
  (__editable__.autonomous_digital_factory-0.1.0.pth) is NOT on the path; the
  import is asserted to resolve from the pinned src.
- Positive: the reproduced bundle digest and verifier verdict are IDENTICAL to the
  in-process run (the verifier is not environment-dependent).
- Negative: a different runtime/dependency pin changes the manifest pin, and a
  bundle verified against the changed pin FAILS (altered pin not silently
  accepted).

The -I subprocess experiment confirmed the identical digest (d51e9ad4...) under
both plain and env-stripped -S -I runs, proving the reproduction is pinned-path,
not inherited-state, driven.

## Summary

| Finding | Prior status | Closure | Now |
|---|---|---|---|
| I1 trust-material independence | OPEN (harness assumed it) | separately-controlled trust fixture, independent pin, producer-manifest-change rejection | harness-level independence DEMONSTRATED |
| I2 clean-environment reproduction | OPEN (same-process determinism) | fresh `-S -I` subprocess, stripped env, pinned path, altered-pin rejection | genuine isolation DEMONSTRATED |

No product defect surfaced; the verifier API needed no change. Both closures are
test-only.

## Three-state gates

| Gate | State | Command |
|---|---|---|
| Artifact implemented | PASS | i1/i2 test files present |
| Component verified | PASS | pytest tests/test_phase_b_integration_i1.py -q + i2 -> 4 passed; full suite 1069 |
| Runtime (live/deploy) verified | NOT TESTED | offline; no deploy |

## Boundary

A harness-level closure is not external assurance. Provider identity/key
provenance, independently-hosted witness, protected external Git hosting,
deployment-grade runtime and clean-admin independence remain NOT ESTABLISHED and
require their own external-deployment GO. No live experiment or deployment is
authorized by this work.
