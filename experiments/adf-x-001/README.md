# ADF-X-EXEC-001 — P1 Minimal Implementation

Experimental branch: `feature/adf-x-exec-001`  
Budget: SGD 0  
Deployment: local only  
Production: still requires separate authorization

## What was added

- `src/adf/contracts/` — GoalContract + VerificationReceipt (frozen, SHA-bound)
- `src/adf/ugqm/` — Deterministic Minimal Engine (UGC v0.1 rules, no LLM)
- `src/adf/avp/` — Five-engine conjunctive independent gate
- `experiments/adf-x-001/synthetic_bug_fix_e2e.py` — Closed-loop demonstration + negative cases
- `tests/test_adf_x_001_contracts.py` — Unit tests

## How to verify locally

```bash
pytest tests/test_adf_x_001_contracts.py -q
python -m experiments.adf-x-001.synthetic_bug_fix_e2e
```

## Important

This implements previously missing capabilities.  
It does **not** claim that a pre-existing production bug was discovered and fixed.  
HipCortex integration and real G2/G3 economic comparison remain later stages.  
No main-branch changes. No production deployment.

## Next (after local PASS)

- Wire into existing ADF planning / release path (still on this branch).
- Add a real controllable bug-fix fixture if desired.
- Independent verification of the full suite before any claim of delivery success.
