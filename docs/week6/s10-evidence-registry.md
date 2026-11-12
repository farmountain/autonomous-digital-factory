# Week 6 · S10 — Evaluation Evidence Registry

Baseline: W6 closure at `f15323fe` · authorization: explicit GO for S10 (registry first, not a planner experiment).
Artifacts: `src/adf/evaluation/evidence_registry.py` · `evidence/week6/s10/coverage.json` · `scripts/week6_s10_seed_registry.py`

## What was built

An immutable, classified registry:

- every row is keyed by its canonical digest — re-adding is a no-op, editing is a
  new row, deletion is impossible through the API;
- every row names a provenance source (path) and the sha256 of that source file;
- every row carries: task/category, spec, planner+harness version, outcome
  (VALID/INVALID/INCONCLUSIVE), cost, failures, interventions;
- every row has exactly one evidence class: historical, controlled_benchmark,
  synthetic, live_experimental.

Permitted use is enforced, not documented:

- synthetic → evaluator_correctness only;
- controlled_benchmark → repeatability;
- historical / live_experimental → baseline, repeatability, candidate_comparison,
  and generalization ONLY when the registry reports ≥2 distinct categories with
  live/historical evidence.

## Seeded honestly from committed evidence (no manufactured rows)

| Class | Count | Source |
|---|---|---|
| live_experimental | 10 | week6/s8/records.json (10 live planner runs) |
| synthetic | 12 | week5/capstone/F01..F12 (fault records — evaluator/fault testing) |
| historical | 2 | week4/v6/runs/{live-valid,live-repair}/trace.json |
| controlled_benchmark | 0 | none acquired yet |

Coverage result (the honest first output):

    records_total              24
    categories with live/historical evidence   ["dependency_resolution_dag_planning"]
    generalization_supported   false

## Acquisition gaps (the S10 honest finding)

Live/historical execution evidence exists for 1 of 5 proposed categories.
The four uncovered categories — evidence collection/provenance, validation/
acceptance, recovery, multi-step decomposition — have no genuine planner-run
evidence. Acquiring them requires executing the planner on genuinely different
task specifications, not manufacturing rows or re-labelling synthetic cases.

## Invariant enforced by tests

Adding synthetic rows cannot raise the live-coverage count. A claim of
generalization raises EvidenceUnsupportedClaim until ≥2 categories have genuine
live/historical rows. The registry therefore cannot be "optimised to 5/5".

## Out of scope / status

No planner experiment ran this session (zero live calls). No adoption, deployment,
policy change, shared memory or multi-tenant claim. The registry is a durable
foundation; comparative experiments belong to a later, separately authorized slice.

## S11 audit preservation requirements (accepted at S10 review)

These are standing constraints for any later acquisition/audit, recorded here so
they survive into the next session:

1. Two categories do not automatically prove generalization.
   - distinct task specifications, not merely different labels
   - explicit category definitions and inclusion criteria
   - independent execution evidence and repeated trials where appropriate
   - a pre-registered acceptance criterion and failure analysis

2. Immutability needs a threat model beyond the API.
   - detect or resist direct SQLite modification
   - verify per-record digest on read and database integrity
   - retain source artifacts and prove registry-rebuild consistency
   - audit changes to registry code and classification rules

3. Evidence eligibility must not be mistaken for evidence quality.
   - the registry enforces which claims are permitted
   - independent review decides whether experiments are rigorous enough to
     support a claim
   - eligibility and scientific sufficiency remain separate gates
