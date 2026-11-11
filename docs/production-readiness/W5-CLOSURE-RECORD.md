# Week 5 closure record

Final commit: `80ecb98` · CI: `43017703851`
Decision: **ACCEPTED WITH EXCEPTIONS** as an engineering milestone.
Production approval: **FALSE**.
Freeze: `80ecb98` is the Week 5 baseline; Week 6 starts from it.

## What the milestone proves

- The accepted Week 4 control plane is hardened by reliability, observability,
  security, tenant/cost, deployment, audit and incident controls.
- 12 fault injections each have a committed result and the G1–G12 verdicts are
  derived from those records, not typed by hand.
- 823 tests, Ruff clean, container suite green at the final commit (after the
  packaging fix that made the earlier claim true).

## What it does not prove

| Area | Status | Why |
|---|---|---|
| Production identity | NOT TESTED | local principal/approval fixtures only |
| Real external provider | NOT TESTED | local SQLite adapters |
| G6 tenant isolation (overall) | NOT TESTED | RLS SQL not executed; checkpoints and future memory not tenant-scoped |
| G11 rollback (overall) | NOT TESTED | release policy evaluated; no deployment, canary or rollback executed |
| G2 observability | PASS for tested scope | in-process tracing; no OTLP exporter or Collector |
| G10 deployment | PASS for tested scope | gate policy; no deployed release operation |
| SLO compliance | NOT MEASURED | definitions and unit-tested arithmetic only |

## Corrections applied to the record

`docs/production-readiness/assessment.json` is preserved untouched.
`docs/production-readiness/assessment-v2.json` is derived from it by
`scripts/week5_assessment_correction.py`, which records the superseded hash.
Changes: G6 → NOT TESTED overall with per-boundary detail; G11 → NOT TESTED
overall; G2 and G10 qualified as scope-limited PASS. Fault results and the
production-approval decision are unchanged.

## Process deviations (recorded, not rewritten)

1. No per-day CI: all seven days were verified once on the final SHA.
2. Container validation ran only at the end, and the W5-D7 message claimed it
   before it was run. The claim was false; `80ecb98` corrected the image and the
   message states the correction.
3. No SBOM. Carried as CF-02.
4. ADRs 010–017 are compact; sufficient as initial decisions, to be expanded as
   the infrastructure items are implemented.

## Evidence hashes

    docs/production-readiness/assessment.json     preserved, hash recorded in v2
    docs/production-readiness/assessment-v2.json  corrected gate record
    evidence/week5/capstone/F01..F12.json          one record per fault
    evidence/week5/traces/workflow.json            DONE, 4 tasks, 4 effects
    evidence/week5/incidents/*.json                three tabletops
