# Phase B — slices 2A + 2B authorization record

Date: 2026-11-13 01:14:02 UTC (chain-backed checkpoint HEAD ba5089c8)
Recorded: 2026-11-13 01:14:02 UTC

## The GO

Secured in the coding-profile session that implements the slices. The session's
opening instruction, verbatim and on its own line:

    authorize on slices 2a, 2b

This is the imperative authorization token for SLICES 2A AND 2B ONLY. It was
given BEFORE any implementation work in that session and before either slice
commit (df65b98, 4273415).

## Scope of this authorization

- Slice 2A: provider-signed execution receipts — receipt bound to request-id +
  model snapshot + completion hash, stored in CAPTURED meta, verified
  independently (V3.1-3 / A10 hard gate). OFFLINE, synthetic secrets only.
- Slice 2B: content-addressed image as the PRIMARY runtime with supplementary
  maps/sitecustomize detection (V3.1-4). OFFLINE, local content images only.

Both slices were authorized as the SEPARATE offline tasks the Phase B ledger
prescribes. This GO does NOT cover anything else.

## Explicitly NOT covered by this GO (unchanged)

- External deployment / third-party witness hosting / provider-supported signing
  / protected Git hosting / deployment-grade runtime: NOT AUTHORIZED.
- Live planner execution: NOT AUTHORIZED.
- Candidate adoption, production policy modification: NOT AUTHORIZED.
- Autonomous learning claims: NOT DEMONSTRATED.

The Phase B imperative-gate convention holds: a recommendation to proceed is
not a GO, and this record does not silently widen the scope of the offline GO.

## Supercedes

The prior Phase B ledger text that read "Slice 2A ... and Slice 2B ... NOT
authorized to begin" (evidence/week6/s13/phase-b-slice1.md) is superseded for
2A/2B by THIS authorization. It is corrected in place so the ledger does not
carry a stale NOT-AUTHORIZED claim that this record contradicts.
