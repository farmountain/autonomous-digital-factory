# Cost governance

Budgets at workflow, task, agent and tool scope, durable in SQLite. Reservation is
one `BEGIN IMMEDIATE` transaction; the threaded test (20 workers, 10 units each,
limit 100) grants exactly ten. Unknown scopes raise instead of defaulting, and a
restart cannot reset spend.

Usage attribution per model call and reconciled provider billing are NOT
IMPLEMENTED; the ledger reserves estimated cost only.

Evidence: src/adf/governance/budget.py, config/governance/budget_policy.yaml,
tests/test_budget.py.
