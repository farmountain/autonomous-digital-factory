"""The live planner experiment records what it claims to record."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import live_planner_experiment as experiment  # noqa: E402


def test_json_is_extracted_from_surrounding_prose():
    text = 'Here is the plan:\n```json\n{"goal": "Build a system"}\n```\nDone.'

    assert experiment.extract_json(text) == {"goal": "Build a system"}


def test_prose_without_json_is_rejected():
    with pytest.raises(ValueError, match="no JSON object"):
        experiment.extract_json("I cannot help with that.")


def test_prompt_carries_every_requirement_and_criterion():
    prompt = experiment.build_prompt("", "")

    for identifier in ("REQ-001", "REQ-009", "AC-001", "AC-010"):
        assert identifier in prompt

    assert "security-critical" in prompt


def test_injected_defect_appears_only_in_the_first_draft():
    first = experiment.build_prompt("DEFECT-MARKER", "", first_attempt=True)
    revision = experiment.build_prompt("DEFECT-MARKER", "", first_attempt=False)

    assert "DEFECT-MARKER" in first
    assert "DEFECT-MARKER" not in revision


def test_revision_prompt_carries_the_validation_error():
    prompt = experiment.build_prompt(
        "", "Unknown dependencies for T3", first_attempt=False
    )

    assert "Unknown dependencies for T3" in prompt


def test_decision_rejects_scope_changes_even_when_valid():
    assert experiment.final_decision(True, True) == "ACCEPTED"
    assert experiment.final_decision(True, False) == "REJECTED_SCOPE"
    assert experiment.final_decision(False, True) == "REJECTED_INVALID"
