# SLO and error budget

Six SLIs (workflow completion, task acceptance, recovery, evidence completeness,
approval latency, release success) with explicit numerator, denominator, window
and exclusions. Empty windows report `ratio=None`, never 100%. Exhaustion is a
policy decision: `FREEZE_RELEASES` by default, with burn-rate severities separate
from exhaustion.

Targets are starting experiments; no production measurement exists.

Evidence: config/reliability/, docs/evidence/59-week5-day1-sre.md,
tests/test_slo.py, tests/test_error_budget.py.
