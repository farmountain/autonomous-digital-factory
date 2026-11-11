"""Effect ledger: duplicate authorized work does not duplicate effects (AC-09)."""

from pathlib import Path

from adf.control.ledger import EffectLedger, idempotency_key


def test_same_key_records_one_effect():
    ledger = EffectLedger()
    first, created_first = ledger.record("RUN-1", "T1", "digest", {"x": 1})
    second, created_second = ledger.record("RUN-1", "T1", "digest", {"x": 2})

    assert created_first is True
    assert created_second is False
    assert first["key"] == second["key"]
    assert ledger.count() == 1


def test_different_plan_digest_is_a_different_effect():
    ledger = EffectLedger()
    ledger.record("RUN-1", "T1", "digest-a")
    ledger.record("RUN-1", "T1", "digest-b")

    assert ledger.count() == 2


def test_different_run_is_a_different_effect():
    ledger = EffectLedger()
    ledger.record("RUN-1", "T1", "digest")
    ledger.record("RUN-2", "T1", "digest")

    assert ledger.count() == 2


def test_key_is_deterministic():
    assert idempotency_key("R", "T", "D") == idempotency_key("R", "T", "D")
    assert idempotency_key("R", "T", "D") != idempotency_key("R", "T2", "D")


def test_entries_expose_payload_and_survive_reopen(tmp_path: Path):
    path = tmp_path / "ledger.db"
    ledger = EffectLedger(path)
    ledger.record("RUN-1", "T1", "digest", {"title": "Task one"})
    ledger.close()

    reopened = EffectLedger(path)

    assert reopened.count() == 1
    assert reopened.entries()[0]["payload"] == {"title": "Task one"}
