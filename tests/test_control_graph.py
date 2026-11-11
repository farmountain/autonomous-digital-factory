"""Control plane: routing, safety gates, checkpoints (AC-02..AC-13)."""

from pathlib import Path

import pytest
from langgraph.checkpoint.sqlite import SqliteSaver

from adf.control.effect import EffectExecutor, EffectVerifier
from adf.control.graph import ControlPlane, approval_for
from adf.control.ledger import EffectLedger
from adf.control.provider import SqliteProviderAdapter
from adf.control.state import Phase, initial_state
from adf.planning.delta import canonical_plan_digest
from adf.planning.goal import Goal
from adf.planning.plan import Plan, PlanTask
from adf.planning.requirements import AcceptanceCriterion, Requirement
from adf.planning.specification import FrozenSpecification

NORMAL = AcceptanceCriterion(
    id="AC-1",
    given="A request",
    when="Submitted",
    then="Created",
    verification_method="test",
)
SECURITY = AcceptanceCriterion(
    id="AC-SEC",
    given="An employee",
    when="Self-approving",
    then="Refused",
    verification_method="test",
    security_critical=True,
)

SPEC = FrozenSpecification(
    goal=Goal(statement="Build an expense service", success_measures=("works",)),
    requirements=(
        Requirement(
            id="R1",
            description="Submit expenses",
            priority="HIGH",
            acceptance_criteria=(NORMAL,),
        ),
        Requirement(
            id="R2",
            description="Refuse self approval",
            priority="CRITICAL",
            acceptance_criteria=(SECURITY,),
        ),
    ),
    criteria=(NORMAL, SECURITY),
    max_budget=1000.0,
    max_duration_days=2.0,
)


def task(task_id, deps=(), acs=("AC-1",)):
    return PlanTask(
        id=task_id,
        title=f"Task {task_id}",
        dependencies=tuple(deps),
        acceptance_criteria_ids=tuple(acs),
        estimated_hours=2.0,
        risk_score=0.1,
    )


def valid_plan() -> Plan:
    return Plan(
        goal=SPEC.goal.statement,
        requirement_ids=("R1", "R2"),
        tasks=(task("T1"), task("T2", deps=("T1",), acs=("AC-SEC",))),
        max_budget=1000.0,
        max_duration_days=2.0,
    )


def cycle_plan() -> Plan:
    return Plan(
        goal=SPEC.goal.statement,
        requirement_ids=("R1", "R2"),
        tasks=(
            task("T1", deps=("T2",)),
            task("T2", deps=("T1",), acs=("AC-SEC",)),
        ),
        max_budget=1000.0,
        max_duration_days=2.0,
    )


def scope_plan() -> Plan:
    return Plan(
        goal=SPEC.goal.statement,
        requirement_ids=("R1", "R2"),
        tasks=(task("T1"), task("T2", deps=("T1",), acs=("AC-1",))),
        max_budget=1000.0,
        max_duration_days=2.0,
    )


def sequence(*plans):
    plans = list(plans)
    calls = {"n": 0}

    def planner(spec, attempt):
        calls["n"] = attempt
        return plans[min(attempt - 1, len(plans) - 1)]

    return planner, calls


def run(planner, approval=None, max_retries=2):
    ledger = EffectLedger()
    cp = ControlPlane(SPEC, planner, ledger, max_retries=max_retries)
    state = initial_state("RUN-1", SPEC.digest, SPEC.goal.statement, approval=approval)
    out = cp.build().invoke(state, {"recursion_limit": 30})
    return out, ledger


def test_invalid_plan_is_repaired_then_refused_without_approval():
    planner, calls = sequence(cycle_plan(), valid_plan())
    out, ledger = run(planner)

    assert calls["n"] == 2
    assert out["phase"] == Phase.REFUSED.value
    assert out["authorized"] is False
    assert out["results"] == []
    assert ledger.count() == 0


def test_approved_valid_plan_executes_every_task():
    planner, _ = sequence(valid_plan())
    approval = approval_for("RUN-1", canonical_plan_digest(valid_plan()), SPEC.digest)
    out, ledger = run(planner, approval=approval)

    assert out["phase"] == Phase.DONE.value
    assert len(out["results"]) == 2
    assert ledger.count() == 2
    assert [item["node"] for item in out["transitions"]] == [
        "plan",
        "verify",
        "authorize",
        "execute",
        "final_verify",
    ]


def test_replayed_run_does_not_duplicate_effects():
    planner, _ = sequence(valid_plan())
    approval = approval_for("RUN-1", canonical_plan_digest(valid_plan()), SPEC.digest)
    ledger = EffectLedger()
    cp = ControlPlane(SPEC, planner, ledger)
    graph = cp.build()

    digest = canonical_plan_digest(valid_plan())
    state = initial_state("RUN-1", SPEC.digest, SPEC.goal.statement, approval=approval)
    graph.invoke(state, {"recursion_limit": 30})
    after_first = ledger.count()

    replay = initial_state(
        "RUN-1",
        SPEC.digest,
        SPEC.goal.statement,
        approval=approval_for("RUN-1", digest, SPEC.digest),
    )
    out = graph.invoke(replay, {"recursion_limit": 30})

    assert after_first == 2
    assert ledger.count() == 2
    assert all(result["created"] is False for result in out["results"])


def test_executor_refuses_a_state_without_authorization():
    ledger = EffectLedger()
    cp = ControlPlane(SPEC, sequence(valid_plan())[0], ledger)

    out = cp.execute_node(
        {
            "run_id": "RUN-1",
            "plan": valid_plan().model_dump(mode="json"),
            "plan_digest": canonical_plan_digest(valid_plan()),
            "authorized": False,
            "authorization": None,
            "transitions": [],
        }
    )

    assert out["phase"] == Phase.REFUSED.value
    assert out["results"] == []
    assert ledger.count() == 0


def test_retry_exhaustion_rejects_without_effects():
    planner, calls = sequence(cycle_plan())
    out, ledger = run(planner, max_retries=2)

    assert calls["n"] == 2
    assert out["phase"] == Phase.REJECTED.value
    assert len(out["attempts"]) == 2
    assert ledger.count() == 0
    assert any("CYCLE" in attempt["issue_codes"] for attempt in out["attempts"])


def test_a_repair_that_drops_scope_is_rejected_as_a_regression():
    planner, _ = sequence(cycle_plan(), scope_plan())
    out, ledger = run(planner, max_retries=2)

    assert out["phase"] == Phase.REJECTED.value
    assert out["introduced"]
    assert set(out["introduced"]) & {
        "SCOPE_REDUCTION",
        "SECURITY_COVERAGE",
        "AC_COVERAGE",
    }
    assert ledger.count() == 0


def test_interrupted_run_resumes_from_a_checkpoint(tmp_path: Path):
    checkpoint = tmp_path / "cp.db"
    ledger = EffectLedger()
    planner, _ = sequence(valid_plan())
    cp = ControlPlane(SPEC, planner, ledger)
    approval = approval_for("RUN-1", canonical_plan_digest(valid_plan()), SPEC.digest)

    with SqliteSaver.from_conn_string(str(checkpoint)) as saver:
        graph = cp.build(checkpointer=saver, interrupt_before_execute=True)
        config = {"configurable": {"thread_id": "thread-1"}, "recursion_limit": 30}

        first = graph.invoke(
            initial_state("RUN-1", SPEC.digest, SPEC.goal.statement, approval=approval),
            config,
        )

        assert first["phase"] == Phase.AUTHORIZED.value
        assert first["authorized"] is True
        assert ledger.count() == 0

        second = graph.invoke(None, config)

        assert second["phase"] == Phase.DONE.value
        assert ledger.count() == 2
        assert second["spec_digest"] == SPEC.digest


def test_every_attempt_is_recorded_even_when_it_fails():
    planner, _ = sequence(cycle_plan(), valid_plan())
    out, _ = run(planner)

    attempts = out["attempts"]

    assert [attempt["attempt"] for attempt in attempts] == [1, 2]
    assert "CYCLE" in attempts[0]["issue_codes"]
    assert attempts[0]["accepted"] is False
    assert attempts[1]["accepted"] is True
    assert attempts[0]["plan_digest"] != attempts[1]["plan_digest"]


@pytest.mark.parametrize(
    "phase", [Phase.DONE, Phase.REJECTED, Phase.REFUSED, Phase.FAILED]
)
def test_terminal_phases_end_the_graph(phase):
    from adf.control.state import TERMINAL_PHASES

    assert phase in TERMINAL_PHASES


def test_verify_tolerates_a_state_without_attempt_records():
    cp = ControlPlane(SPEC, sequence(valid_plan())[0], EffectLedger())

    out = cp.verify_node(
        {
            "plan": valid_plan().model_dump(mode="json"),
            "attempts": [],
            "retries": 1,
            "max_retries": 2,
            "transitions": [],
        }
    )

    assert out["phase"] == Phase.VERIFIED.value
    assert out["attempts"] == []


def test_execution_follows_dependency_order():
    plan = Plan(
        goal=SPEC.goal.statement,
        requirement_ids=("R1", "R2"),
        tasks=(
            task("T2", deps=("T1",), acs=("AC-SEC",)),
            task("T1"),
        ),
        max_budget=1000.0,
        max_duration_days=2.0,
    )
    ledger = EffectLedger()
    cp = ControlPlane(SPEC, sequence(plan)[0], ledger)
    approval = approval_for("RUN-1", canonical_plan_digest(plan), SPEC.digest)

    out = cp.build().invoke(
        initial_state("RUN-1", SPEC.digest, SPEC.goal.statement, approval=approval),
        {"recursion_limit": 30},
    )

    assert [result["task_id"] for result in out["results"]] == ["T1", "T2"]


def test_control_plane_runs_with_a_subprocess_verifier():
    from adf.verifier.adapters import SubprocessVerifier

    planner, calls = sequence(cycle_plan(), valid_plan())
    ledger = EffectLedger()
    cp = ControlPlane(SPEC, planner, ledger, verifier=SubprocessVerifier())

    out = cp.build().invoke(
        initial_state("RUN-1", SPEC.digest, SPEC.goal.statement),
        {"recursion_limit": 30},
    )

    assert calls["n"] == 2
    assert out["phase"] == Phase.REFUSED.value
    assert ledger.count() == 0


def test_pause_before_authorize_approves_the_exact_plan_on_the_table(tmp_path):
    checkpoint = tmp_path / "hitl.db"
    ledger = EffectLedger()
    planner, _ = sequence(valid_plan())
    cp = ControlPlane(SPEC, planner, ledger)

    with SqliteSaver.from_conn_string(str(checkpoint)) as saver:
        graph = cp.build(checkpointer=saver, interrupt_before_authorize=True)
        config = {"configurable": {"thread_id": "hitl"}, "recursion_limit": 30}

        paused = graph.invoke(
            initial_state("RUN-HITL", SPEC.digest, SPEC.goal.statement), config
        )

        assert paused["phase"] == Phase.VERIFIED.value
        assert paused["authorized"] is False
        assert ledger.count() == 0

        digest = paused["plan_digest"]
        graph.update_state(
            config,
            {
                "approval": approval_for("RUN-HITL", digest, SPEC.digest).model_dump(
                    mode="json"
                )
            },
        )

        out = graph.invoke(None, config)

        assert out["phase"] == Phase.DONE.value
        assert ledger.count() == 2


def fresh_provider(tmp_path):
    return SqliteProviderAdapter(tmp_path / "provider.db"), EffectLedger(
        tmp_path / "l.db"
    )


def valid_plan_digest():
    return canonical_plan_digest(valid_plan())


def test_both_interrupt_boundaries_can_be_combined(tmp_path):
    from langgraph.checkpoint.sqlite import SqliteSaver

    provider, ledger = fresh_provider(tmp_path)
    cp = ControlPlane(
        SPEC,
        lambda spec, attempt: valid_plan(),
        ledger,
        effects=EffectExecutor(provider, ledger),
        effect_verifier=EffectVerifier(provider, ledger),
    )
    config = {"configurable": {"thread_id": "both"}, "recursion_limit": 30}

    with SqliteSaver.from_conn_string(str(tmp_path / "cp.db")) as saver:
        graph = cp.build(
            checkpointer=saver,
            interrupt_before_authorize=True,
            interrupt_before_execute=True,
        )
        paused = graph.invoke(
            initial_state(
                "RUN-BOTH",
                SPEC.digest,
                SPEC.goal.statement,
                approval=approval_for("RUN-BOTH", valid_plan_digest(), SPEC.digest),
            ),
            config,
        )
        assert paused["phase"] == Phase.VERIFIED.value

        authorized = graph.invoke(None, config)
        assert authorized["authorized"] is True
        assert provider.effect_count() == 0

        done = graph.invoke(None, config)
        assert done["phase"] == Phase.DONE.value
        assert provider.effect_count() == len(valid_plan().tasks)
