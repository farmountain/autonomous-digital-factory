# Week 6 completion record — Evaluation & Learning

Date: 2026-11-28. Sessions W6-D1..D7 executed under the 12-week syllabus plan
(docs/planning/adf-12-week-plan.yaml). Every session gate is machine-run by
scripts/adf_plan_gate_runner.py; evidence records are in
evidence/plan/sessions/W6-D*.json.

## Gate table

| Gate | Status | Proof |
|---|---|---|
| G1 Evaluation Contract | PASS | dataset id/version + evaluator version bound into contract_id; tests/plan/test_w6_d1.py |
| G2 Benchmark | PASS (corpus) | 50 tasks / 10 categories, independent AC + evidence requirements; tests/plan/test_w6_d2.py. No live agent has executed the corpus: benchmark RESULTS are NOT MEASURED. |
| G3 Scoring | PASS | a failed hard gate forces FAILED despite 1.0 acceptance (test_w6_d1) |
| G4 Statistical Reporting | PASS | n, Wilson 95% interval, per-arm deltas (test_w6_d2) |
| G5 Episodic Memory | PASS | episodic record must cite evidence refs (test_w6_d3) |
| G6 Semantic Memory | PASS | semantic record must declare source + scope (test_w6_d3) |
| G7 Procedural Memory | PASS | procedural record must declare preconditions + verification (test_w6_d3) |
| G8 Memory Promotion | PASS | ACTIVE only with verified evidence in the same scope; deprecated retained (test_w6_d3) |
| G9 HipCortex Adapter | PARTIAL — external NOT TESTED | Memory Contract + local reference adapter pass (test_w6_d4); real HipCortex process is not integrated and EXTERNAL_HIPCORTEX_VALIDATED is False |
| G10 Strategy Learning | PASS (offline) | bandit updates only from verified+evidence-complete outcomes; live strategy performance NOT MEASURED (test_w6_d5) |
| G11 Regression Gate | PASS | silent capability loss and denominator tampering block approval even when the aggregate improves (test_w6_d6) |
| G12 Controlled Improvement | PASS | approval is provenance-bound, self-approval rejected, deployment_allowed stays False (test_w6_d6) |

## Capstone (D7)

Synthetic memory A/B harness: pre-registration frozen before the run, 100 raw
outcomes (50 tasks x 2 arms), fixed denominator, Wilson intervals, costs None.
Result: no_plan 32/50, freeform 31/50 — NO improvement observed. This is a
harness result, not a learning claim; evidence class is synthetic and the report
lists live planner execution, real HipCortex retrieval and provider cost as
NOT TESTED. Artifacts: evidence/week6/w6-capstone/.

## Verification commands

    .venv/bin/python scripts/adf_plan_gate_runner.py --all
    .venv/bin/python -m pytest -q            # 1168 passed
    .venv/bin/ruff check .                   # clean
    .venv/bin/ruff format --check .          # 404 files formatted

Runner result at the time of writing: PASS 7, FAIL 0, NOT_IMPLEMENTED 54.

## Honest limits

- ADF-50 is defined and validated as data; no agent has been run against it.
- Memory stores are in-process; no durable or cross-system persistence is claimed.
- HipCortex integration is a contract plus local reference adapter only.
- The capstone is synthetic; no live model was called and no improvement is claimed.
- G9 remains PARTIAL and is recorded in OPEN-GATE-REMINDERS.md until a real
  HipCortex process is exercised under its own authorization.
