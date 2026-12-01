# Task CLAUDE-EXEC-1 — bounded retry helper

Requirement: R-RETRY-1. The factory needs a small retry utility for transient
operations, with deterministic tests and no network access.

Deliverables (only these paths may change):

- `src/adf/ops/retry.py`
- `tests/plan/test_retry.py`

Interface:

    def bounded_retry(
        operation: Callable[[], T],
        *,
        attempts: int = 3,
        base_delay: float = 0.01,
        max_delay: float = 1.0,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> T

Rules:

1. Return the first successful result.
2. On failure, call `sleeper` with exponential backoff (`base_delay * 2**n`,
   capped at `max_delay`) and retry, up to `attempts` total calls.
3. Re-raise the last exception when every attempt fails.
4. `attempts < 1` raises `ValueError`.
5. No logging, no global state, no network.

Acceptance commands (all must exit 0):

    python -m pytest -q tests/plan/test_retry.py
    ruff check src/adf/ops/retry.py tests/plan/test_retry.py
    ruff format --check src/adf/ops/retry.py tests/plan/test_retry.py

Required tests: first-call success, retry-then-success with recorded delays,
exhaustion re-raises the final exception, and `attempts=0` rejected.
