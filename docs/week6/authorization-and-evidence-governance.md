# Week 6 — Authorization and Evidence Governance

Status: frozen decision · commit per this record · not an authorization to run anything.

## Two independent control planes

ADF requires two separately enforced controls:

1. **Execution governance** — whether an experiment or operation is authorized.
2. **Evidence governance** — whether the resulting observations support the claims
   being made.

They are independent: an authorized run can still produce evidence that does not
support an improvement claim, and a well-supported claim can still lack
authorization to act.

## Authorization rules (adopted 2026-11-12)

- Any ambiguity about authorization defaults to **NOT AUTHORIZED**.
- An explicit **GO** must be honoured, and later reviews must not retroactively
  reinterpret it into a different decision.
- A STOP boundary controls the next action; experimentation is paused until an
  explicit GO is issued.

## Mandatory corrections before any future experiment

Required regardless of the outcome of this audit:

1. **Pre-registration first** — commit the complete experiment specification,
   acceptance criteria, sample size, stopping rules and their digest BEFORE any
   live execution. A source constant is not an immutable, independently auditable
   pre-registration artifact.
2. **Parser diagnosis** — reproduce the baseline output-format failure offline and
   identify the precise extraction incompatibility.
3. **Separate planner quality from parser compatibility** — evaluate raw planner
   output and the normalized plan independently; the 0/3-vs-3/3 provenance result
   does not establish improved planning, only a narrower compatibility hypothesis.
4. **Cost reconciliation** — reconcile per-run estimates against the experiment
   ledger; do not report aggregate cost as verified until reconciled.
5. **Independent review** — an experiment design and its acceptance criteria must
   be reviewed before GO is granted.

## S12 provenance hypothesis (recorded, not relabelled)

Dependency-explicit prompting may improve compatibility between planner output and
the downstream plan-extraction interface. This is narrower than improved reasoning
or general planning capability and is currently OPEN. The original 0/3 baseline
runs are INCONCLUSIVE-by-no-parseable-plan and are not relabelled as planning
failures.

## Programme state (unchanged)

S12 execution AUTHORIZED (explicit GO) · S12 audit ACCEPTED · provenance hypothesis
OPEN · comparative improvement NOT ESTABLISHED · generalization NOT DEMONSTRATED ·
autonomous learning NOT DEMONSTRATED · baseline replacement NOT AUTHORIZED ·
production self-improvement / automatic adoption / autonomous policy change
NOT AUTHORIZED · further experiments PAUSED.