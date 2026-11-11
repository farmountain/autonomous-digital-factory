"""W4-V4 workstream A: TaskExecution is the executor's source of truth."""

from langgraph.checkpoint.sqlite import SqliteSaver
from test_control_graph import SPEC, valid_plan

from adf.control.graph import ControlPlane, approval_for
from adf.control.ledger import EffectLedger, idempotency_key
from adf.control.state import Phase, initial_state
from adf.control.task_state import TaskState
from adf.planning.delta import canonical_plan_digest

RUN = "RUN-STATE"


def run_graph(tmp_path):
    ledger = EffectLedger(tmp_path / "l.db")
    cp = ControlPlane(SPEC, lambda spec, attempt: valid_plan(), ledger)
    digest = canonical_plan_digest(valid_plan())

    with SqliteSaver.from_conn_string(str(tmp_path / "cp.db")) as saver:
        graph = cp.build(checkpointer=saver)
        out = graph.invoke(
            initial_state(
                RUN,
                SPEC.digest,
                SPEC.goal.statement,
                approval=approval_for(RUN, digest, SPEC.digest),
            ),
            {"configurable": {"thread_id": "t"}, "recursion_limit": 30},
        )

    return out, ledger, digest


def test_every_task_follows_the_state_machine(tmp_path):
    out, ledger, digest = run_graph(tmp_path)

    assert out["phase"] == Phase.DONE.value

    for task_id in ("T1", "T2"):
        transitions = [
            (item["from_state"], item["to_state"])
            for item in ledger.transitions(RUN)
            if item["task_id"] == task_id
        ]

        assert transitions == [
            ("PLANNED", "STARTED"),
            ("STARTED", "EFFECT_CONFIRMED"),
            ("EFFECT_CONFIRMED", "VERIFIED"),
        ]


def test_task_results_are_a_projection_of_persisted_state(tmp_path):
    out, ledger, digest = run_graph(tmp_path)

    for result in out["results"]:
        persisted = ledger.task_state(RUN, result["task_id"], digest)

        assert persisted == result["status"]


def test_transition_evidence_is_attributable(tmp_path):
    _, ledger, digest = run_graph(tmp_path)
    record = ledger.transitions(RUN)[0]

    assert record["task_id"] == "T1"
    assert record["plan_digest"] == digest
    assert record["attempt_id"] == f"{RUN}:attempt-1"
    assert record["idempotency_key"] == idempotency_key(RUN, "T1", digest)
    assert record["evidence_ref"].startswith("sink:")
    assert record["seq"] == 1


def test_final_verification_rejects_missing_execution_state(tmp_path):
    ledger = EffectLedger(tmp_path / "l.db")
    cp = ControlPlane(SPEC, lambda spec, attempt: valid_plan(), ledger)

    out = cp.final_verify_node(
        {
            "run_id": RUN,
            "plan": valid_plan().model_dump(mode="json"),
            "plan_digest": canonical_plan_digest(valid_plan()),
            "transitions": [],
        }
    )

    assert out["phase"] == Phase.FAILED.value
    assert "no execution state" in out["error"]


def test_final_verification_rejects_a_started_task(tmp_path):
    ledger = EffectLedger(tmp_path / "l.db")
    digest = canonical_plan_digest(valid_plan())
    cp = ControlPlane(SPEC, lambda spec, attempt: valid_plan(), ledger)

    for task_id in ("T1", "T2"):
        ledger.save_task_state(RUN, task_id, digest, TaskState.STARTED.value, 0)

    out = cp.final_verify_node(
        {
            "run_id": RUN,
            "plan": valid_plan().model_dump(mode="json"),
            "plan_digest": digest,
            "transitions": [],
        }
    )

    assert out["phase"] == Phase.FAILED.value
    assert "STARTED" in out["error"]


def test_executor_cannot_be_entered_without_authorization(tmp_path):
    ledger = EffectLedger(tmp_path / "l.db")
    cp = ControlPlane(SPEC, lambda spec, attempt: valid_plan(), ledger)

    out = cp.execute_node(
        {
            "run_id": RUN,
            "plan": valid_plan().model_dump(mode="json"),
            "plan_digest": canonical_plan_digest(valid_plan()),
            "authorized": False,
            "authorization": None,
            "transitions": [],
        }
    )

    assert out["phase"] == Phase.REFUSED.value
    assert ledger.count() == 0
    assert ledger.transitions(RUN) == []
