# Week 6 · S8 — reproducible comparative evaluation (pilot)

Baseline: `ed4c27bc` · live planner (deepseek-flash) · frozen prompts/spec/estimator.
Evidence: `evidence/week6/s8/{summary,records}.json`.

## S7 execution accounting (reconciled)

The S7 experiment ran as three script invocations, each executing BOTH arms
(two planner calls per script run). The "three executions" statement meant three
script runs, not three model calls.

| Run | Script | Arm(s) run | Harness | Result | Cost (approx, est) | In verdict? |
|---|---|---|---|---|---|---|
| 1 | `week6_s7_experiment.py` | baseline + candidate | defective (wrong dep field) | both marked invalid by harness bug | ~$0.05 | No |
| 2 | same script | baseline + candidate | defective (wrong validation arg) | both marked invalid by harness bug | ~$0.08 | No |
| 3 | same script | baseline + candidate | fixed | baseline valid, candidate valid | ~$0.09 | Yes |

Total model calls: 6 across 3 script runs; recorded verdict comes from run 3
only. Cost ~$0.30 estimated across all three; the two defective runs are retained
in this audit trail, not counted as model behaviour.

## S7 dataset usage (clarified)

ADF-10 (12 committed Week 5 fault cases) is provenance used to choose the
comparison focus. Those 12 cases were NOT replayed as 12 distinct planner jobs,
so they are not evaluation cases in the S7/S8 experiments. Both experiments
evaluate the planner against the single expense-management specification from
Week 4. This is documented in summary.json and the S7 record.

## S8 experiment (10 live planner calls, n=5 per arm)

Frozen before running: baseline prompt, candidate prompt (dependency-evidence
injection), model (deepseek-flash), client, spec, evaluator version.

Per-arm aggregates:

| Metric | Baseline | Candidate |
|---|---|---|
| Acceptance (valid/runs) | 1/5 (0.20) | 3/5 (0.60) |
| Tasks (mean) | 4.6 | 5.4 |
| Cost per run (mean, est USD) | 0.0361 | 0.0421 |
| Cost per accepted task (mean) | 0.0451 | 0.0124 |
| Issue counts (invalid runs) | TIME_BUDGET present | TIME_BUDGET 2 |

Paired deltas (candidate - baseline): cost +$0.006, tasks +0.8.

Gate result: `candidate raised issues: {'TIME_BUDGET': 2}` — conservative: any
candidate invalid run with an issue blocks. Baseline also carried issues; the
gate does not claim the baseline was clean.

## Interpretation — do not overclaim

- Candidate acceptance correlated higher (3/5 vs 1/5) and cost-per-accepted-task
  was lower, but n=5 per arm is an exploratory minimum.
- This is a directional observation, not an established improvement, not a
  statistically significant result, and not a reason to replace the baseline.
- No variance-based confidence interval, no dependency-correctness ground truth
  beyond DAG validity + plan-issue rules, no human-intervention measurement.
- Verdict: candidate is viable for continued evaluation; improvement not
  established.

## Out of scope (unchanged)

No adoption, no production deployment, no policy/permission change, no shared
memory, no multi-tenant claim, no HipCortex, no ADF-50. Week 6 capstone not
authorized.
