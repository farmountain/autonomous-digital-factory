from pathlib import Path

import pytest

from adf.pilot.ledger import BudgetExceeded, BudgetLedger, BudgetLimits


def test_preflight_allows_under_cumulative(tmp_path: Path):
    ledger = BudgetLedger(tmp_path / "ledger.jsonl")
    ledger.append("P", 1, 0.5)
    ledger.preflight(
        "P", BudgetLimits(per_attempt=1.0, cumulative=2.0, attempts=3), 0.5
    )
    assert ledger.spent("P") == 0.5


def test_preflight_refuses_cumulative_overflow(tmp_path: Path):
    ledger = BudgetLedger(tmp_path / "ledger.jsonl")
    ledger.append("P", 1, 1.5)
    with pytest.raises(BudgetExceeded, match="cumulative"):
        ledger.preflight("P", BudgetLimits(1.0, 2.0, 3), 0.6)


def test_preflight_refuses_attempt_overflow(tmp_path: Path):
    ledger = BudgetLedger(tmp_path / "ledger.jsonl")
    for attempt in range(3):
        ledger.append("P", attempt + 1, 0.1)
    with pytest.raises(BudgetExceeded, match="attempt"):
        ledger.preflight("P", BudgetLimits(1.0, 2.0, 3), 0.1)


def test_tamper_is_detected(tmp_path: Path):
    path = tmp_path / "ledger.jsonl"
    ledger = BudgetLedger(path)
    ledger.append("P", 1, 0.2)
    path.write_text(path.read_text().replace("0.2", "0.1"))
    assert ledger.verify() is False
