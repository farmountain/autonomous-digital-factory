# Week 6 · Session 6 closure note — gate corrections

Commit: `9432ba6` (Session 6) · session-6 assessment corrected below.

## Gate corrections (applied to the reported matrix)

| Gate | Reported | Corrected | Reason |
|---|---|---|---|
| G4 bounded experiment | PASS | **PARTIAL** | time budget is caller-supplied bookkeeping; no wall-clock enforcement |
| G8 authorized reviewer | PASS | **PARTIAL** | reviewer is a fixture contract, not an authenticated identity |

G9 (approval cannot deploy) and G10 (no protected-control change) remain PASS
for the tested scope: there is no deployment function in the workflow, and
candidate construction rejects protected-control changes. Neither is a
production guarantee.

G11 regression gate and G12 controlled improvement remain PARTIAL (enforced in
code, no real benchmark or end-to-end candidate validated).

## W6-S7 pilot record (committed at this session)

`evidence/week6/s7/`:
- `dataset.json` — ADF-10 pilot, 12 cases traced to Week 5 capstone fault
  records, dataset digest `aa167c30c910c6ef…`.
- `pre-registration.json` — acceptance rules and budget declared before running
  the arms.
- `experiment.json` — one real baseline and one candidate live-planner run,
  independently validated.

Result: baseline valid, candidate valid, verdict **GO (exploratory, n=1)**.
No confidence interval is claimed; the report states a single run per arm is not
statistically significant.

Harness honesty: three runs of the experiment script were executed because the
first two had a wrong dependency-field name and a wrong validation argument —
both arms were re-run after each fix so the recorded result comes from correct
validation, and the wasted calls are disclosed. Neither bug was the model's
behaviour.

## Out of scope (unchanged)

No ADF-50, no multi-tenant claim, no shared memory, no HipCortex, no strategy
learning, no production promotion. Week 6 capstone is not authorized.
