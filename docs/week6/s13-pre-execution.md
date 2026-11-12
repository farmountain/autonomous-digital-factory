# Week 6 · S13 — pre-execution prerequisites (NO live calls)

Authorization: "authorise s13" — GO for S13. Per the frozen governance prerequisites,
this phase builds only the offline prerequisites and STOPS at the independent-review
gate. NO live planner call was made. The actual experiment run is not yet authorized
until the design is reviewed and a confirming GO is issued.

## What this phase delivered (offline, deterministic)

1. Pre-registration enforcement (`src/adf/evaluation/preregistration.py`)
   Fixes the S12 integrity FAIL. `freeze()` writes an immutable artifact with a
   self-embedded digest and frozen_at timestamp; `load_and_verify()` refuses any
   missing or modified artifact, so an experiment run cannot start without a valid,
   committed pre-registration. Tests prove modification is rejected.

2. Raw-vs-normalized separation (`src/adf/governance/raw_vs_normalized.py`)
   Raw planner output and the normalized plan are assessed on independent axes.
   Extraction failure is labelled INCONCLUSIVE_BY_EXTRACTION, never a planning
   failure. Tests prove a valid plan and an extraction failure are not conflated.

3. Offline reconciliation + parser-diagnosis gap (`evidence/week6/s13/prereq.json`)
   - Cost: the per-run sum from the S12 ledger ($1.1107) reconciles exactly with
     the recorded aggregate. reconciled = true.
   - Parser diagnosis: raw_output_persisted_in_s12_ledger = 0. The S11/S12 harness
     discarded raw planner output, so the baseline provenance extraction
     incompatibility CANNOT be reproduced offline from existing records. S13's
     experiment must capture raw output before parsing.

## The parser-diagnosis finding (item 2 of the mandatory list)

The three baseline provenance runs were INCONCLUSIVE with no plan digest, and no
raw output was retained. This is the blocker for offline diagnosis: the failure
cannot be inspected from the ledger. Therefore the S13 experiment pre-registration
must require capturing raw planner output pre-extraction; otherwise the same
diagnostic gap repeats.

## Pending the review gate

- Pre-registered S13 experiment spec: NOT frozen yet.
- Raw-output capture in the harness: required for S13, not implemented this phase.
- Independent review of design + acceptance criteria: REQUIRED before any live run.
- Live execution: NOT AUTHORIZED by this phase.

Programme state unchanged: comparative improvement NOT ESTABLISHED; generalization
and autonomous learning NOT DEMONSTRATED; baseline replacement and all
authorization-bound statuses NOT AUTHORIZED; experiments paused pending review of
the S13 design.