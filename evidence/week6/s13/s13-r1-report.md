# Week 6 · S13-R1 — Evidence Integrity & Experimental Validity Remediation

Status: OFFLINE. Zero live planner calls. Fixes are bound to the file SHA-256
digests recorded below and to this report's commit.

## Scope

Implements the six remediation workstreams for Claude's findings (B1–B3, M1–M9),
with a regression test for each critical finding, without rewriting any S12 raw
observations.

## Changed artifacts (SHA-256 bound)

| Artifact | SHA-256 | Workstream |
|---|---|---|
| src/adf/evaluation/preregistration.py | f750caff…171e62 | W3 — external anchor, no-overwrite, schema validation |
| src/adf/evaluation/raw_capture.py | 1e5dd9f3…5af459 | W2 — capture unchanged; deprecated digest-keyed writes |
| src/adf/evaluation/raw_store.py | 93bb395c…1ff4 | W2 — run-scoped immutable store, hash-chained manifest |
| src/adf/governance/output_classification.py | ecb4179d…8ae3f6 | W1 — output taxonomy, never latency/cost-based |
| src/adf/governance/cost_accounting.py | 6a2f3873…3a9cb | W4 — corrected denominators, arithmetic-vs-billing |
| src/adf/governance/claim_ceiling.py | d6d009c5…e0cf | W6 — allowed/prohibited claim bounds |
| scripts/week6_s13_remediation.py | d262f7c8…5f207 | W5 — reconciliation + correction record |
| tests/test_week6_s13.py | e7e53517…2e33a | store-based raw tests (B3) |
| tests/test_week6_s13_r1.py | 87e6cdc4…a6c7b | regression per finding |
| evidence/week6/s13/correction-record.json | c729905e…406f | W5 — claim disposition |

## Workstream-Finding mapping and regression evidence

- W1 output_classification (B2): taxonomy REFUSAL / TRUNCATED / EMPTY_OUTPUT /
  EXTRACTION_FAILURE / INVALID_PLAN / VALID_PLAN / PROVIDER_ERROR / INCONCLUSIVE.
  classify_raw has NO latency or cost parameter (test asserts the signature);
  absent bytes -> INCONCLUSIVE (never reclassified from the ledger); refusal and
  truncation markers distinguished; extraction failure only assigned to
  complete-looking output. S12 baseline INCONCLUSIVE runs remain INCONCLUSIVE.
- W2 raw_store (B3): artifacts keyed by run_id; exclusive create (no overwrite —
  FileExistsError test); identical outputs from distinct runs both retained
  (collision test); hash-chained append-only manifest; tamper detected (raw
  content and chain tests). digest-keyed persist_and_verify deprecated.
- W3 preregistration (M7): freeze refuses overwrite and empty documents; load_and_verify
  schema-checks, verifies the embedded digest, and cross-checks an external anchor;
  external_anchor writes the bare digest to its own .sha256 object.
- W4 cost_accounting (M6): corrected per-arm cost-per-accepted-task over VALID-run
  tasks only; arithmetic vs billing reconciliation kept distinct. Corrected S12
  figures: baseline $0.008679, candidate $0.008797 — candidate MARGINALLY more
  expensive, reversing the prior claim. Prior pooled (invalid) formula retained for
  audit: baseline $0.020195, candidate $0.015427.
- W5 remediation script + correction-record.json: prior claims classified
  INVALID / UNSETTLED / STILL-VALID; legacy S12 records unmodified; INCONCLUSIVE
  baseline runs not relabelled.
- W6 claim_ceiling (M8): prohibited phrases (planner-quality claim without the
  pre-defined blind-rubric criterion, cost-efficiency without billing
  reconciliation, generalization beyond provenance, replacement recommendation,
  autonomous-learning claim) are rejected; descriptive per-axis counts allowed.

## Regression test summary

tests/test_week6_s13_r1.py (11 tests) + tests/test_week6_s13.py (updated store
tests). Total suite 971 passed host + container, Ruff clean.

## Disposition for Claude re-review

Per the remediation requirement, only the changed artifacts above are submitted
for the targeted Claude re-review; the S12 historical raw records and audit remain
untouched except for interpretation (correction-record.json supersedes prior claims,
never the underlying observations).
