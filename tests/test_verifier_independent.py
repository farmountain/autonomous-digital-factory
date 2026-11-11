"""W4-V1: the verifier must be independent in data, logic and process."""

import copy
import json
import subprocess
import sys

import pytest

from adf.planning.plan import Plan
from adf.planning.validator import collect_plan_issues
from adf.verifier.adapters import InProcessVerifier, SubprocessVerifier
from adf.verifier.contract import VerifierRequest, VerifierResult, canonical_digest
from adf.verifier.independent import verify

SPEC = {
    "goal": {"statement": "Build an expense service", "success_measures": ["works"]},
    "requirements": [
        {
            "id": "R1",
            "description": "Submit expenses",
            "priority": "HIGH",
            "acceptance_criteria": [
                {
                    "id": "AC-1",
                    "given": "A request",
                    "when": "Submitted",
                    "then": "Created",
                    "verification_method": "test",
                    "measurable": True,
                    "security_critical": False,
                }
            ],
        },
        {
            "id": "R2",
            "description": "Refuse self approval",
            "priority": "CRITICAL",
            "acceptance_criteria": [
                {
                    "id": "AC-SEC",
                    "given": "An employee",
                    "when": "Self-approving",
                    "then": "Refused",
                    "verification_method": "test",
                    "measurable": True,
                    "security_critical": True,
                }
            ],
        },
    ],
    "criteria": [
        {
            "id": "AC-1",
            "given": "A request",
            "when": "Submitted",
            "then": "Created",
            "verification_method": "test",
            "measurable": True,
            "security_critical": False,
        },
        {
            "id": "AC-SEC",
            "given": "An employee",
            "when": "Self-approving",
            "then": "Refused",
            "verification_method": "test",
            "measurable": True,
            "security_critical": True,
        },
    ],
    "version": "1.0.0",
    "max_budget": 1000.0,
    "max_duration_days": 2.0,
}


def task(task_id, deps=(), acs=("AC-1",), hours=2.0, risk=0.1):
    return {
        "id": task_id,
        "title": f"Task {task_id}",
        "description": "",
        "dependencies": list(deps),
        "acceptance_criteria_ids": list(acs),
        "estimated_hours": hours,
        "risk_score": risk,
    }


def plan(**overrides):
    payload = {
        "goal": "Build an expense service",
        "assumptions": [],
        "requirement_ids": ["R1", "R2"],
        "tasks": [task("T1"), task("T2", deps=("T1",), acs=("AC-SEC",))],
        "max_budget": 1000.0,
        "max_duration_days": 2.0,
    }
    payload.update(overrides)
    return payload


def run(plan_payload, claimed=None, spec=SPEC, spec_digest=None):
    return verify(
        VerifierRequest(
            specification=spec,
            plan=plan_payload,
            plan_digest=claimed,
            spec_digest=spec_digest,
        )
    )


def test_a_valid_plan_passes_every_check():
    result = run(plan(), claimed=canonical_digest(plan()))

    assert result.ok is True
    assert result.checks_run == (
        "plan_digest",
        "spec_digest",
        "structure",
        "graph",
        "scope",
        "coverage",
        "budget",
    )


def test_cycle_is_detected():
    cyclic = plan(tasks=[task("T1", deps=("T2",)), task("T2", deps=("T1",))])

    assert "CYCLE" in run(cyclic).codes()


def test_unknown_dependency_is_detected():
    broken = plan(tasks=[task("T1", deps=("GHOST",)), task("T2", acs=("AC-SEC",))])

    assert "UNKNOWN_DEPENDENCY" in run(broken).codes()


def test_duplicate_task_id_is_detected():
    duplicated = plan(tasks=[task("T1"), task("T1", acs=("AC-SEC",))])

    assert "DUPLICATE_TASK_ID" in run(duplicated).codes()


def test_goal_drift_and_scope_changes_are_detected():
    changed = plan(goal="Build something else", requirement_ids=["R1"])

    codes = run(changed).codes()

    assert "GOAL_CHANGED" in codes
    assert "SCOPE_REDUCTION" in codes
    # AC-SEC is still covered by a task, but its owning requirement was dropped.
    assert "TRACEABILITY" in codes


def test_unknown_requirement_is_detected():
    added = plan(requirement_ids=["R1", "R2", "R9"])

    assert "REQUIREMENT_OUTSIDE_SPEC" in run(added).codes()


def test_unknown_criterion_is_detected():
    broken = plan(
        tasks=[task("T1", acs=("AC-1", "AC-404")), task("T2", acs=("AC-SEC",))]
    )

    assert "UNKNOWN_CRITERION" in run(broken).codes()


def test_security_coverage_is_a_separate_issue():
    uncovered = plan(tasks=[task("T1")])

    codes = run(uncovered).codes()

    assert "SECURITY_COVERAGE" in codes
    assert "AC_COVERAGE" in codes


def test_traceability_requires_the_owning_requirement():
    # AC-SEC is owned by R2, which the plan does not list.
    crossed = plan(requirement_ids=["R1"], tasks=[task("T1", acs=("AC-1", "AC-SEC"))])

    assert "TRACEABILITY" in run(crossed).codes()


def test_digest_mismatch_is_detected_after_mutation():
    accepted = plan()
    claimed = canonical_digest(accepted)
    mutated = copy.deepcopy(accepted)
    mutated["tasks"][1]["dependencies"] = ["GHOST"]

    codes = run(mutated, claimed=claimed).codes()

    assert "PLAN_DIGEST_MISMATCH" in codes
    assert "UNKNOWN_DEPENDENCY" in codes


def test_specification_digest_is_bound():
    result = run(plan(), spec_digest="0" * 64)

    assert "SPEC_DIGEST_MISMATCH" in result.codes()


def test_malformed_tasks_are_rejected_by_structure_checks():
    broken = plan(
        tasks=[
            task("T1", hours=0),
            task("T2", risk=1.5),
            {"id": "", "dependencies": []},
            "not-a-task",
        ]
    )

    codes = run(broken).codes()

    assert "TASK_HOURS_INVALID" in codes
    assert "TASK_RISK_INVALID" in codes
    assert "TASK_ID_INVALID" in codes
    assert "MALFORMED_TASK" in codes


def test_missing_or_empty_tasks_are_rejected():
    assert "NO_TASKS" in run(plan(tasks=[])).codes()


def test_reordering_tasks_does_not_change_the_verdict():
    tasks = [task("T1"), task("T2", deps=("T1",), acs=("AC-SEC",))]

    assert run(plan(tasks=list(reversed(tasks)))).ok is True


def test_verifier_does_not_mutate_its_inputs():
    payload = plan()
    before = copy.deepcopy(payload)
    spec = copy.deepcopy(SPEC)

    run(payload)

    assert payload == before
    assert SPEC == spec


def test_result_is_immutable():
    result = run(plan())

    with pytest.raises(ValueError):
        result.ok = False


# -- required independence tests ---------------------------------------------


def test_planner_validator_defect_does_not_hide_a_cycle(monkeypatch):
    """Independence test 1: break the planner validator; the verifier still fails."""

    import adf.planning.validator as planner_validator

    monkeypatch.setattr(planner_validator, "collect_plan_issues", lambda *args: [])
    monkeypatch.setattr(planner_validator, "validate_plan", lambda *args: [])

    cyclic = plan(
        tasks=[task("T1", deps=("T2",)), task("T2", deps=("T1",), acs=("AC-SEC",))]
    )

    planner_says_valid = not planner_validator.collect_plan_issues(Plan(**cyclic))
    verifier_says_valid = run(cyclic).ok

    assert planner_says_valid is True
    assert verifier_says_valid is False


def test_verifier_defect_is_visible_to_an_independent_oracle(monkeypatch):
    """Independence test 2: break one verifier check; a separate oracle disagrees."""

    import adf.verifier.independent as verifier

    monkeypatch.setattr(verifier, "_check_graph", lambda plan: [])

    cyclic = plan(
        tasks=[task("T1", deps=("T2",)), task("T2", deps=("T1",), acs=("AC-SEC",))]
    )
    result = run(cyclic)

    # Oracle: follow the edges by hand, independent of both implementations.
    edges = {
        (dependency, task["id"])
        for task in cyclic["tasks"]
        for dependency in task["dependencies"]
    }
    oracle_sees_cycle = ("T1", "T2") in edges and ("T2", "T1") in edges

    assert oracle_sees_cycle is True
    assert result.ok is True  # the defect is real: verification missed it


def test_mutation_after_acceptance_is_rejected():
    """Independence test 3."""

    accepted = plan()
    digest = canonical_digest(accepted)
    tampered = copy.deepcopy(accepted)
    tampered["tasks"][0]["estimated_hours"] = 99

    result = run(tampered, claimed=digest)

    assert result.ok is False
    assert "PLAN_DIGEST_MISMATCH" in result.codes()


@pytest.mark.parametrize(
    ("mutation", "expected_code"),
    [
        (lambda p: p["requirement_ids"].pop(), "SCOPE_REDUCTION"),
        (lambda p: p["tasks"].append(task("T1")), "DUPLICATE_TASK_ID"),
        (lambda p: p.update({"criteria_extra": 1}), "PLAN_DIGEST_MISMATCH"),
    ],
)
def test_missing_duplicated_and_altered_inputs_are_rejected(mutation, expected_code):
    """Independence test 4 (requirements, tasks, serialized shape)."""

    payload = plan()
    claimed = canonical_digest(payload)
    mutation(payload)

    assert expected_code in run(payload, claimed=claimed).codes()


def test_verifier_has_no_access_to_ledger_or_state():
    """Independence test 5: the contract carries data only."""

    request = VerifierRequest(specification=SPEC, plan=plan())

    assert set(request.model_dump()) == {
        "specification",
        "plan",
        "plan_digest",
        "spec_digest",
    }


# -- process isolation -------------------------------------------------------


def test_subprocess_verifier_agrees_on_a_valid_plan():
    result = SubprocessVerifier().verify(SPEC, plan(), canonical_digest(plan()))

    assert isinstance(result, VerifierResult)
    assert result.ok is True


def test_subprocess_verifier_detects_a_cycle():
    cyclic = plan(
        tasks=[task("T1", deps=("T2",)), task("T2", deps=("T1",), acs=("AC-SEC",))]
    )

    assert "CYCLE" in SubprocessVerifier().verify(SPEC, cyclic).codes()


def test_cli_rejects_invalid_json():
    completed = subprocess.run(
        [sys.executable, "-m", "adf.verifier"],
        input="not json",
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 2
    assert json.loads(completed.stdout)["ok"] is False


# -- differential agreement with the planner's validator ---------------------


def test_differential_agreement_on_valid_and_invalid_plans():
    from adf.planning.specification import FrozenSpecification

    specification = FrozenSpecification(**SPEC)
    verifier = InProcessVerifier()

    corpus = [
        plan(),
        plan(tasks=[task("T1"), task("T2", deps=("T1",), acs=("AC-SEC",))]),
        plan(
            tasks=[task("T1", deps=("T2",)), task("T2", deps=("T1",), acs=("AC-SEC",))]
        ),
        plan(tasks=[task("T1", deps=("GHOST",)), task("T2", acs=("AC-SEC",))]),
        plan(tasks=[task("T1")]),
        plan(requirement_ids=["R1"], tasks=[task("T1", acs=("AC-1", "AC-SEC"))]),
        plan(
            requirement_ids=["R1", "R9"],
            tasks=[task("T1"), task("T2", acs=("AC-SEC",))],
        ),
    ]

    # The verifier is a superset of the planner's rules (it also checks
    # traceability), so agreement is one-directional:
    #   planner rejects  => verifier must reject (no shared blind spot)
    #   verifier accepts => planner must accept (no false accept upstream)
    for payload in corpus:
        planner_ok = not collect_plan_issues(Plan(**payload), specification.criteria)
        verifier_ok = verifier.verify(SPEC, payload).ok

        if not planner_ok:
            assert not verifier_ok, payload

        if verifier_ok:
            assert planner_ok, payload


def test_self_dependency_is_detected():
    broken = plan(tasks=[task("T1", deps=("T1",)), task("T2", acs=("AC-SEC",))])

    assert "SELF_DEPENDENCY" in run(broken).codes()


def test_plan_budget_and_duration_cannot_exceed_the_frozen_limits():
    richer = plan(max_budget=5000.0, max_duration_days=9.0)

    codes = run(richer).codes()

    assert "CONSTRAINT_LOOSENED" in codes
    assert codes.count("CONSTRAINT_LOOSENED") >= 2


def test_duration_above_the_frozen_limit_is_caught_by_the_budget_check():
    stretched = plan(max_duration_days=2.5)

    assert "CONSTRAINT_LOOSENED" in run(stretched).codes()


def test_codes_helper_lists_every_issue():
    broken = plan(tasks=[])

    result = run(broken)

    assert result.codes() == tuple(issue.code for issue in result.issues)


def test_subprocess_verifier_raises_when_the_process_fails():
    with pytest.raises(RuntimeError, match="Verifier process failed"):
        SubprocessVerifier(python="/bin/false").verify(SPEC, plan())


def test_issue_identity_is_stable_for_delta_comparison():
    from adf.verifier.contract import VerifierIssue

    left = VerifierIssue(code="CYCLE", message="one wording", task_id="T1")
    right = VerifierIssue(code="CYCLE", message="different wording", task_id="T1")
    other = VerifierIssue(code="CYCLE", message="one wording", task_id="T2")

    assert left.identity() == right.identity()
    assert left.identity() != other.identity()
