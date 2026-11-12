# Week 6 · S9 — evaluation integrity and cross-task generalization

Baseline: `89d51bce` · no new live calls this session (generalization cannot be
fabricated by repeating the same task). Evidence: `evidence/week6/s9/integrity.json`.

## Issue A — S8 cost-per-accepted-task reconciled

Formula (published in the artifact and a test):

    acceptance rule     : a run counts when it validates clean
                          (DAG check + collect_plan_issues on the plan)
    accepted_tasks      : sum(task_count) over VALID runs only
    cost_per_accepted   : total_arm_estimated_cost / accepted_tasks
    invalid-plan tasks  : excluded from accepted_tasks

Reproduced from the ten individual S8 run records — the committed S8 values
(baseline 0.0451, candidate 0.0124) are correct. The S8 values were not wrong;
they were not yet provable from the records. They now are. Marked as reconciled,
not discarded.

## Issue B — absolute vs relative gates separated

    absolute (adoption): any candidate INVALID blocks adoption, regardless of the
      baseline's own failure rate. Conservative by design.
    relative (regression): candidate invalid rate 2/5 vs baseline 4/5 →
      candidate is NOT worse than baseline on this sample.

The S8 strict gate is an absolute adoption gate, not evidence that the candidate
regressed relative to baseline. integrity.json states this explicitly.

## Outcomes vocabulary (VALID / INVALID / INCONCLUSIVE)

Every S8 run is classified: valid → VALID; provider error or no classified issue
→ INCONCLUSIVE; otherwise INVALID. Comparative scoring only applies to VALID
runs. INCONCLUSIVE is never converted into a pass.

## Issue C — generalization is NOT demonstrated

The category-evidence inventory shows only one of the five proposed categories
(dependency resolution / DAG planning under the expense spec) has genuine
planner-run evidence. Precision: that one category supported **five repeated
runs per arm** in S8, i.e. one task specification executed repeatedly, not a
single planner execution. Repetition tests repeatability, not cross-task
generalization. The other four categories — evidence collection, validation
acceptance, recovery, multi-step decomposition — have no genuine planner-run
records in the repository, so they were recorded as such rather than populated
with invented cases.

Therefore: cross-task generalization is NOT DEMONSTRATED, and that is the correct,
evidence-backed outcome. This session intentionally added no new live calls,
because running the same task again would not create a second category.

## S8 assessment (unchanged)

S8-G5 PARTIAL (retry/intervention not measured) · S8-G7 now PARTIAL → reconciled
formula (provisional is resolved for the formula; the low sample makes the point
estimate unstable) · S8-G8 PARTIAL at pilot coverage.

## Week 6 status (unchanged)

S6 substrate ACCEPTED WITH LIMITATIONS · S7 COMPLETE · S8 COMPLETE ·
comparative improvement NOT DEMONSTRATED · G11/G12 PARTIAL · Week 6 capstone NOT
AUTHORIZED · production self-improvement NOT AUTHORIZED.
