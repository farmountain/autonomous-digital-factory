"""Structured goal and Bayesian evidence update."""

import pytest

from adf.planning.assumptions import posterior_probability
from adf.planning.goal import Goal


def test_goal_requires_success_measures():
    with pytest.raises(ValueError):
        Goal(statement="Build an expense system", success_measures=())


def test_goal_statement_must_be_substantial():
    with pytest.raises(ValueError):
        Goal(statement="short", success_measures=("Employees submit expenses",))


def test_goal_reports_uncovered_success_measures():
    goal = Goal(
        statement="Build an enterprise expense management system",
        success_measures=("expenses are submittable", "reports are authorized"),
        constraints=("must use the approved database",),
        out_of_scope=("payroll integration",),
    )

    uncovered = goal.uncovered_measures({"expenses are submittable": "REQ-001"})

    assert uncovered == ("reports are authorized",)


def test_posterior_moves_from_prior_toward_certainty():
    posterior = posterior_probability(prior=0.5, sensitivity=0.9, false_positive=0.1)

    assert posterior == pytest.approx(0.9)


def test_posterior_stays_low_for_a_rare_hypothesis():
    posterior = posterior_probability(prior=0.05, sensitivity=0.9, false_positive=0.2)

    assert posterior == pytest.approx(0.045 / 0.235)


def test_posterior_rejects_impossible_probabilities():
    with pytest.raises(ValueError):
        posterior_probability(prior=1.5, sensitivity=0.9, false_positive=0.1)

    with pytest.raises(ValueError):
        posterior_probability(prior=0.5, sensitivity=0.9, false_positive=1.2)


def test_posterior_rejects_evidence_that_cannot_occur():
    with pytest.raises(ValueError):
        posterior_probability(prior=0.0, sensitivity=0.0, false_positive=0.0)
