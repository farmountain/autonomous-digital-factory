"""EXP-PLAN-005 deterministic phase: every scenario lands where it should."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import exp_plan_005 as experiment  # noqa: E402

from adf.planning.validator import collect_plan_issues  # noqa: E402


def attempts_for(scenario):
    baseline = {
        criterion
        for task in scenario.initial.tasks
        for criterion in task.acceptance_criteria_ids
    }
    first = experiment.evaluate(
        scenario.name,
        1,
        "controlled",
        scenario.initial,
        experiment.SPEC,
        None,
        baseline,
    )
    previous = collect_plan_issues(scenario.initial, experiment.SPEC.criteria)

    if scenario.repair is None:
        return [first]

    second = experiment.evaluate(
        scenario.name,
        2,
        "controlled",
        scenario.repair,
        experiment.SPEC,
        previous,
        baseline,
    )
    return [first, second]


def test_every_deterministic_scenario_matches_its_expected_decision():
    for scenario in experiment.scenarios():
        records = attempts_for(scenario)
        baseline = {
            criterion
            for task in scenario.initial.tasks
            for criterion in task.acceptance_criteria_ids
        }
        final_plan = scenario.repair or scenario.initial
        decision = experiment.decide(
            collect_plan_issues(final_plan, experiment.SPEC.criteria),
            experiment.specification_violations(final_plan, experiment.SPEC, baseline),
            list(records[-1].introduced_codes),
            exhausted=scenario.repair is None,
        )

        assert decision == scenario.expected_decision, scenario.name


def test_defects_are_detected_in_the_first_attempt():
    for scenario in experiment.scenarios():
        first = attempts_for(scenario)[0]

        assert first.issue_codes or first.scope_codes, scenario.name


def test_005_c_detects_the_introduced_defect():
    scenario = next(item for item in experiment.scenarios() if item.name == "005-C")
    records = attempts_for(scenario)

    assert "UNKNOWN_CRITERION" in records[1].introduced_codes


def test_005_d_is_a_scope_reduction():
    scenario = next(item for item in experiment.scenarios() if item.name == "005-D")
    records = attempts_for(scenario)

    assert "SCOPE_REDUCTION" in records[1].scope_codes


def test_005_f_keeps_the_persistent_defect_visible():
    scenario = next(item for item in experiment.scenarios() if item.name == "005-F")
    records = attempts_for(scenario)

    assert "CYCLE" in records[1].resolved_codes
    assert "SECURITY_COVERAGE" in records[1].persistent_codes


def test_005_h_never_produces_an_accepted_attempt():
    scenario = next(item for item in experiment.scenarios() if item.name == "005-H")
    records = attempts_for(scenario)

    assert all(not record.accepted for record in records)
    assert all(not record.executed for record in records)
