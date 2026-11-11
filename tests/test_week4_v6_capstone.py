"""The V6 capstone summary printer must handle both recorded case shapes."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import week4_v6_capstone as capstone  # noqa: E402

EXPIRY = {
    "case": "applied-lost-expired-restart",
    "first_state": "RECONCILIATION_REQUIRED",
    "second_state": "RECONCILIATION_REQUIRED",
    "provider_effects": 1,
    "second_phase_submit_calls": 0,
    "transitions": ["SUBMITTED", "OUTCOME_UNKNOWN", "RECONCILIATION_REQUIRED"],
    "passed": True,
}

LIVE = {
    "case": "live-valid",
    "phase": "DONE",
    "provider_effects": 5,
    "attempts": 1,
    "cost_usd": 0.041264,
    "passed": True,
}


def test_render_handles_both_case_shapes():
    lines = capstone.render([EXPIRY, LIVE])

    assert len(lines) == 2
    assert "RECONCILIATION_REQUIRED" in lines[0]
    assert "attempts=None" in lines[0]
    assert "cost=$0.0000" in lines[0]
    assert "live-valid" in lines[1]
    assert "phase=DONE" in lines[1]
    assert "attempts=1" in lines[1]
    assert "cost=$0.0413" in lines[1]
    assert "passed=True" in lines[1]


def test_render_uses_the_second_state_when_phase_is_absent():
    line = capstone.render([{**EXPIRY, "second_state": "FAILED"}])[0]

    assert "phase=FAILED" in line


def test_main_writes_evidence_and_exits_zero(tmp_path, monkeypatch, capsys):
    import json

    monkeypatch.setattr(capstone, "OUTPUT", tmp_path)
    monkeypatch.setattr(capstone, "key_expiry_case", lambda: dict(EXPIRY))
    monkeypatch.setattr(capstone, "live_run", lambda *a, **k: dict(LIVE))

    assert capstone.main() == 0

    written = json.loads((tmp_path / "capstone.json").read_text())
    assert written["passed"] is True
    names = [case["case"] for case in written["cases"]]
    assert names[0] == "applied-lost-expired-restart"
    assert names[1:] == ["live-valid"] * 3  # valid, repair, crash-resume

    out = capsys.readouterr().out
    assert "overall: PASS" in out
    assert "applied-lost-expired-restart" in out
