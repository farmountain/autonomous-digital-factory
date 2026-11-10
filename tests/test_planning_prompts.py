from adf.planning.prompts import PLANNER_SYSTEM_PROMPT


def test_prompt_requires_a_dag():
    assert "directed acyclic graph" in PLANNER_SYSTEM_PROMPT


def test_prompt_requires_acceptance_criteria_coverage():
    assert "Every critical requirement must map to acceptance criteria" in (
        PLANNER_SYSTEM_PROMPT
    )


def test_prompt_forbids_execution_and_approval():
    assert "Do not execute tools" in PLANNER_SYSTEM_PROMPT
    assert "Do not approve deployment" in PLANNER_SYSTEM_PROMPT


def test_prompt_returns_schema_data_only():
    assert "Return only data matching the supplied schema" in PLANNER_SYSTEM_PROMPT
