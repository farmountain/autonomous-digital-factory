"""Execution budget primitives.

Week 1 only guards against unbounded retries (INV-008). Cost, risk and time
budgets arrive with the execution policy work in a later week.
"""

MAX_RETRIES = 3


def can_retry(retry_count: int) -> bool:
    """Return True only for a retry counter inside [0, MAX_RETRIES)."""

    return 0 <= retry_count < MAX_RETRIES

import json  # probe
