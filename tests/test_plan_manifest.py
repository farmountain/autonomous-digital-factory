"""The 61-session plan manifest and its gate runner are themselves verifiable."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import adf_plan_gate_runner as runner  # noqa: E402

MANIFEST = REPO / "docs" / "planning" / "adf-12-week-plan.yaml"


@pytest.fixture(scope="module")
def manifest() -> dict:
    return yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))


def test_manifest_has_all_61_sessions(manifest):
    sessions = manifest["sessions"]
    assert len(sessions) == 61
    per_week = {}
    for session in sessions:
        per_week[session["week"]] = per_week.get(session["week"], 0) + 1
    assert per_week == {
        "W6": 7,
        "W7": 7,
        "W8": 7,
        "W9": 7,
        "W10": 7,
        "W11": 7,
        "W12": 7,
        "W13": 12,
    }


def test_manifest_sessions_have_measurable_acceptance(manifest):
    ids = [s["id"] for s in manifest["sessions"]]
    assert len(ids) == len(set(ids))
    ac_ids = []
    for session in manifest["sessions"]:
        assert session["gates"], session["id"]
        assert session["test_file"].startswith("tests/plan/")
        assert session["evidence_file"].startswith("evidence/plan/sessions/")
        assert len(session["acceptance"]) >= 2
        for ac in session["acceptance"]:
            assert ac["statement"].strip()
            assert ac["verify"].strip()
            ac_ids.append(ac["id"])
    assert len(ac_ids) == len(set(ac_ids))


def test_runner_pass_fail_and_not_implemented(tmp_path):
    test_file = tmp_path / "tests" / "plan" / "test_demo.py"
    test_file.parent.mkdir(parents=True)
    test_file.write_text("def test_ok(): assert True\n", encoding="utf-8")
    passing = {
        "id": "W0-D1",
        "week": "W0",
        "title": "demo",
        "gates": ["G1"],
        "test_file": "tests/plan/test_demo.py",
        "evidence_file": "evidence/plan/sessions/W0-D1.json",
        "acceptance": [
            {
                "id": "W0-D1-AC1",
                "statement": "runs the test",
                "verify": "pytest -q tests/plan/test_demo.py",
            },
            {
                "id": "W0-D1-AC2",
                "statement": "runs the test again",
                "verify": "pytest -q tests/plan/test_demo.py",
            },
        ],
    }
    failing = {
        **passing,
        "id": "W0-D2",
        "acceptance": [
            {
                "id": "W0-D2-AC1",
                "statement": "no matching test",
                "verify": "pytest -q tests/plan/test_demo.py -k does_not_exist",
            },
        ],
    }
    missing = {**passing, "id": "W0-D3", "test_file": "tests/plan/test_absent.py"}

    records = [runner.run_session(s, cwd=tmp_path) for s in (passing, failing, missing)]
    assert [r["status"] for r in records] == ["PASS", "FAIL", "NOT_IMPLEMENTED"]

    status = runner.summarise(
        {"sessions": [passing, failing, missing]},
        records,
        status_file=tmp_path / "status.json",
        reminders=tmp_path / "reminders.md",
    )
    assert status["counts"] == {
        "PASS": 1,
        "FAIL": 1,
        "NOT_IMPLEMENTED": 1,
        "NOT_RUN": 0,
    }
    text = (tmp_path / "reminders.md").read_text(encoding="utf-8")
    assert "W0-D2" in text and "W0-D3" in text and "W0-D1" not in text


def test_written_evidence_round_trips(tmp_path):
    record = {
        "session_id": "W0-D1",
        "status": "PASS",
        "reason": "",
        "acceptance": [{"id": "W0-D1-AC1", "passed": True}],
    }
    path = runner.write_evidence(record, evidence_dir=tmp_path)
    assert json.loads(path.read_text())["session_id"] == "W0-D1"
    assert runner.check_evidence("W0-D1", evidence_dir=tmp_path) == 0


def test_w6_is_the_first_open_block(manifest):
    passed = set()
    status_file = REPO / "evidence" / "plan" / "status.json"
    if status_file.is_file():
        status = json.loads(status_file.read_text())
        passed = {row["id"] for row in status["sessions"] if row["status"] == "PASS"}
    if not passed:
        assert manifest["sessions"][0]["week"] == "W6"
