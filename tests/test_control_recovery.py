"""W4-V3: crash injection, recovery and effect reconciliation (V3-01..V3-08)."""

import pytest
from langgraph.checkpoint.sqlite import SqliteSaver
from test_control_graph import SPEC, valid_plan

from adf.control.crash import CrashPlan, InjectedCrash
from adf.control.graph import ControlPlane, approval_for
from adf.control.ledger import EffectLedger, idempotency_key
from adf.control.state import Phase, initial_state
from adf.control.task_state import IllegalTaskTransition, TaskExecution, TaskState
from adf.planning.delta import canonical_plan_digest

RUN = "RUN-V3"
THREAD = "thread-v3"


class Harness:
    def __init__(self, tmp_path):
        self.tmp_path = tmp_path
        self.ledger_path = tmp_path / "ledger.db"
        self.checkpoint_path = tmp_path / "cp.db"
        self.digest = canonical_plan_digest(valid_plan())

    def open_ledger(self) -> EffectLedger:
        return EffectLedger(self.ledger_path)

    def run(self, crash: CrashPlan | None = None, steps=None, resume: bool = False):
        ledger = self.open_ledger()
        cp = ControlPlane(
            SPEC,
            lambda specification, attempt: valid_plan(),
            ledger,
            crash_plan=crash,
            steps_by_task=steps,
        )
        config = {"configurable": {"thread_id": THREAD}, "recursion_limit": 30}

        with SqliteSaver.from_conn_string(str(self.checkpoint_path)) as saver:
            graph = cp.build(checkpointer=saver)
            payload = (
                None
                if resume
                else initial_state(
                    RUN,
                    SPEC.digest,
                    SPEC.goal.statement,
                    approval=approval_for(RUN, self.digest, SPEC.digest),
                )
            )
            out = graph.invoke(payload, config)

        ledger.close()
        return out

    def counts(self) -> tuple[int, int]:
        ledger = self.open_ledger()
        try:
            return ledger.count(), sum(
                ledger.sink_step_count(idempotency_key(RUN, task_id, self.digest))
                for task_id in ("T1", "T2")
            )
        finally:
            ledger.close()

    def task_state(self, task_id: str) -> tuple[bool, int]:
        ledger = self.open_ledger()
        try:
            key = idempotency_key(RUN, task_id, self.digest)
            return ledger.is_confirmed(key), ledger.sink_step_count(key)
        finally:
            ledger.close()


@pytest.fixture
def harness(tmp_path) -> Harness:
    return Harness(tmp_path)


def test_v3_01_crash_before_task(harness):
    with pytest.raises(InjectedCrash):
        harness.run(CrashPlan("before_task", task_id="T1"))

    assert harness.counts()[0] == 0

    out = harness.run(resume=True)

    assert out["phase"] == Phase.DONE.value
    assert harness.counts()[0] == 2


def test_v3_02_crash_before_effect(harness):
    with pytest.raises(InjectedCrash):
        harness.run(CrashPlan("before_effect", task_id="T1"))

    assert harness.task_state("T1") == (False, 0)

    out = harness.run(resume=True)

    assert out["phase"] == Phase.DONE.value
    assert harness.counts() == (2, 2)


def test_v3_03_crash_after_effect_before_ledger_reconciles(harness):
    with pytest.raises(InjectedCrash):
        harness.run(CrashPlan("after_effect_before_ledger", task_id="T1"))

    confirmed, steps = harness.task_state("T1")

    assert confirmed is False
    assert steps == 1  # the effect landed, the ledger did not confirm it

    out = harness.run(resume=True)

    assert out["phase"] == Phase.DONE.value
    assert harness.task_state("T1") == (True, 1)  # reconciled, not re-applied
    assert harness.counts() == (2, 2)
    assert out["recovery"] == [{"task_id": "T1", "action": "reconciled", "steps": 1}]
    statuses = {result["task_id"]: result["status"] for result in out["results"]}
    assert statuses["T1"] == "VERIFIED"  # final projection of persisted state


def test_v3_04_crash_after_ledger_before_checkpoint(harness):
    with pytest.raises(InjectedCrash):
        harness.run(CrashPlan("after_ledger_before_checkpoint", task_id="T1"))

    assert harness.task_state("T1") == (True, 1)

    out = harness.run(resume=True)

    assert out["phase"] == Phase.DONE.value
    assert harness.counts() == (2, 2)  # no duplicate effect
    statuses = {result["task_id"]: result["status"] for result in out["results"]}
    assert statuses["T1"] == "VERIFIED"


def test_v3_05_crash_between_tasks_preserves_completed_work(harness):
    with pytest.raises(InjectedCrash):
        harness.run(CrashPlan("between_tasks", task_id="T1"))

    confirmed, _ = harness.task_state("T1")

    assert confirmed is True

    out = harness.run(resume=True)

    assert out["phase"] == Phase.DONE.value
    assert harness.counts() == (2, 2)


def test_v3_06_crash_during_a_multi_step_task(harness):
    steps = {"T2": 3}

    with pytest.raises(InjectedCrash):
        harness.run(CrashPlan("during_multi_step", task_id="T2"), steps=steps)

    assert harness.task_state("T2") == (False, 1)  # one step applied, two to go

    out = harness.run(steps=steps, resume=True)

    assert out["phase"] == Phase.DONE.value
    assert harness.task_state("T2") == (True, 3)
    assert harness.counts() == (2, 4)  # T1 has 1 step, T2 has 3


def test_v3_07_crash_before_final_verification_does_not_reexecute(harness):
    with pytest.raises(InjectedCrash):
        harness.run(CrashPlan("before_final_verify"))

    assert harness.counts() == (2, 2)

    out = harness.run(resume=True)

    assert out["phase"] == Phase.DONE.value
    assert harness.counts() == (2, 2)


def test_v3_08_crash_during_recovery_is_idempotent(harness):
    ledger = harness.open_ledger()
    key = idempotency_key(RUN, "T1", harness.digest)
    ledger.apply_step(key, 1)
    ledger.close()

    with pytest.raises(InjectedCrash):
        harness.run(CrashPlan("during_recovery", task_id="T1"))

    assert harness.task_state("T1") == (False, 1)

    out = harness.run(resume=True)

    assert out["phase"] == Phase.DONE.value
    assert harness.task_state("T1") == (True, 1)
    assert harness.counts() == (2, 2)


def test_repeated_recovery_does_not_add_effects(harness):
    with pytest.raises(InjectedCrash):
        harness.run(CrashPlan("after_effect_before_ledger", task_id="T1"))

    harness.run(resume=True)
    before = harness.counts()

    out = harness.run(resume=True)

    assert out["phase"] == Phase.DONE.value
    assert harness.counts() == before


def test_crashed_run_cannot_reach_done_without_resume(harness):
    with pytest.raises(InjectedCrash):
        harness.run(CrashPlan("after_effect_before_ledger", task_id="T2"))

    assert harness.counts()[0] == 1  # T1 confirmed, T2 not


def test_task_state_machine_rejects_illegal_moves():
    execution = TaskExecution(task_id="T1")

    started = execution.move(TaskState.STARTED)
    unknown = started.move(TaskState.OUTCOME_UNKNOWN)
    reconciling = unknown.move(TaskState.RECONCILIATION_REQUIRED)
    confirmed = reconciling.move(TaskState.EFFECT_CONFIRMED)
    verified = confirmed.move(TaskState.VERIFIED)

    assert verified.state is TaskState.VERIFIED

    with pytest.raises(IllegalTaskTransition):
        verified.move(TaskState.STARTED)

    with pytest.raises(IllegalTaskTransition):
        TaskExecution(task_id="T1").move(TaskState.VERIFIED)


def test_started_is_not_success():
    started = TaskExecution(task_id="T1").move(TaskState.STARTED)

    assert started.state is not TaskState.VERIFIED
    assert started.state is not TaskState.EFFECT_CONFIRMED


def test_unknown_crash_point_is_rejected():
    with pytest.raises(ValueError, match="Unknown crash point"):
        CrashPlan("halfway")


def test_crash_plan_respects_its_task_filter():
    plan = CrashPlan("before_task", task_id="T9")
    plan.hit("before_task", "T1")  # different task: no crash

    with pytest.raises(InjectedCrash):
        plan.hit("before_task", "T9")


def test_crash_plan_ignores_hits_without_a_task_when_filtered():
    plan = CrashPlan("before_task", task_id="T1")
    plan.hit("before_task", None)  # no task context: no crash

    assert plan.fired is False


def test_disabled_and_already_fired_plans_do_not_crash_again():
    disabled = CrashPlan()
    disabled.hit("before_task")  # no crash configured

    once = CrashPlan("before_task")

    with pytest.raises(InjectedCrash):
        once.hit("before_task")

    once.hit("before_task")  # fired once: no second crash
    assert once.fired is True
