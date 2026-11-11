# Runbook — verification

## Purpose

Produce acceptance evidence for a task without trusting the implementer's claim.

## Steps

1. Confirm the working tree state: `git status`, `git rev-parse --short HEAD`.
2. Run the suite: `.venv/bin/python -m pytest -q`.
3. Run static checks: `.venv/bin/ruff check .` and `.venv/bin/ruff format --check .`.
4. Run the independent collector and store the record:

   ```bash
   .venv/bin/python scripts/collect_evidence.py \
       --task <TASK-ID> --criterion <AC-ID> --output evidence/<TASK-ID> \
       -- python -m pytest -q
   ```

5. Confirm the record's `status`, `exit_code` and `digest`.
6. Run the sandboxed verifier: `docker compose run --rm adf-verifier`.

## Rules

- A missing check is a failed check.
- A FAILED record blocks acceptance; keep it.
- Evidence must carry the task id; an unbound record is not evidence.
