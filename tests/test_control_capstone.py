"""Week 4 capstone: the whole control loop, end to end."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import week4_capstone  # noqa: E402


def test_capstone_passes_every_check(tmp_path):
    report = week4_capstone.run_capstone(tmp_path / "capstone.json")

    assert report["passed"] is True
    assert all(item["passed"] for item in report["checks"])
    assert len(report["checks"]) == 11


def test_capstone_writes_a_machine_readable_report(tmp_path):
    target = tmp_path / "capstone.json"
    week4_capstone.run_capstone(target)

    payload = json.loads(target.read_text())

    assert payload["run"] == "WEEK4-CAPSTONE"
    assert payload["refused_phase"] == "REFUSED"
    assert payload["resumed_phase"] == "DONE"
    assert len(payload["effects"]) == 4
    assert payload["spec_digest"] == week4_capstone.build_specification().digest


def test_capstone_records_the_full_transition_trail(tmp_path):
    report = week4_capstone.run_capstone(tmp_path / "capstone.json")
    nodes = [item["node"] for item in report["transitions"]]

    assert nodes == [
        "plan",
        "verify",
        "plan",
        "verify",
        "authorize",
        "execute",
        "final_verify",
    ]
    assert all(
        item["seq"] == index + 1 for index, item in enumerate(report["transitions"])
    )
