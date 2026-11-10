"""Independent contract oracle for the harness baseline experiment.

Imports the arm's `adf_task` package and checks the same 13 behaviours for
both arms. Prints one JSON line per check plus a summary.

Run: PYTHONPATH=<arm dir> python contract_check.py
"""

import json
import sys
import uuid


def load():
    from adf_task import (  # noqa: PLC0415
        Evidence,
        EvidenceResult,
        EvidenceType,
        Task,
        TaskStatus,
        can_retry,
        transition_task,
    )

    return {
        "Evidence": Evidence,
        "EvidenceResult": EvidenceResult,
        "EvidenceType": EvidenceType,
        "Task": Task,
        "TaskStatus": TaskStatus,
        "can_retry": can_retry,
        "transition_task": transition_task,
    }


def main() -> int:
    api = load()
    Task = api["Task"]
    TaskStatus = api["TaskStatus"]
    Evidence = api["Evidence"]
    EvidenceResult = api["EvidenceResult"]
    EvidenceType = api["EvidenceType"]
    transition = api["transition_task"]
    can_retry = api["can_retry"]

    results: list[dict] = []

    def check(name: str, fn) -> None:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 - a failed check is data
            results.append(
                {"check": name, "pass": False, "error": f"{type(exc).__name__}: {exc}"}
            )
        else:
            results.append({"check": name, "pass": True, "error": None})

    def raises(fn) -> bool:
        try:
            fn()
        except Exception:
            return True
        return False

    def new_task(**kwargs):
        # Both arms were told Task has a description field; pass it explicitly
        # so the score measures the invariants, not constructor defaults.
        return Task(title="Build an API", description="Build an API for tests", **kwargs)

    def accepted_task():
        task = new_task()
        for step in ("PLANNED", "READY", "EXECUTING", "VERIFYING"):
            task = transition(task, TaskStatus(step))
        evidence = Evidence(
            subject_id=task.id,
            evidence_type=EvidenceType.UNIT_TEST,
            result=EvidenceResult.PASS,
            executor="pytest",
        )
        return transition(task, TaskStatus.ACCEPTED, evidence=[evidence])

    def c1():
        task = new_task()
        assert task.status == TaskStatus.CREATED, task.status
        assert isinstance(task.status, TaskStatus), type(task.status)

    def c2():
        assert raises(lambda: Task(title="")), "empty title accepted"
        assert raises(lambda: Task(title="ab")), "2-char title accepted"

    def c3():
        task = new_task()
        assert raises(lambda: setattr(task, "status", TaskStatus.PLANNED)), "mutable"

    def c4():
        assert raises(lambda: Task(title="Build an API", nope=1)), "extra accepted"

    def c5():
        assert accepted_task().status == TaskStatus.ACCEPTED

    def c6():
        assert raises(lambda: transition(new_task(), TaskStatus.ACCEPTED))

    def c7():
        task = new_task()
        for step in ("PLANNED", "READY", "EXECUTING", "VERIFYING"):
            task = transition(task, TaskStatus(step))
        assert raises(lambda: transition(task, TaskStatus.ACCEPTED))

    def c8():
        task = new_task()
        for step in ("PLANNED", "READY", "EXECUTING", "VERIFYING"):
            task = transition(task, TaskStatus(step))
        other = uuid.uuid4()
        evidence = Evidence(
            subject_id=other,
            evidence_type=EvidenceType.UNIT_TEST,
            result=EvidenceResult.PASS,
            executor="pytest",
        )
        assert raises(lambda: transition(task, TaskStatus.ACCEPTED, evidence=[evidence]))

    def c9():
        task = new_task()
        for step in ("PLANNED", "READY", "EXECUTING"):
            task = transition(task, TaskStatus(step))
        assert raises(lambda: transition(task, TaskStatus.FAILED))

    def c10():
        task = new_task()
        for step in ("PLANNED", "READY", "EXECUTING"):
            task = transition(task, TaskStatus(step))
        failed = transition(task, TaskStatus.FAILED, failure_reason="tests failed")
        assert failed.status == TaskStatus.FAILED
        assert transition(failed, TaskStatus.READY).status == TaskStatus.READY

    def c11():
        assert all(can_retry(n) for n in (0, 1, 2))
        assert not any(can_retry(n) for n in (3, 100))

    def c12():
        planned = transition(new_task(), "PLANNED")
        assert isinstance(planned.status, TaskStatus), type(planned.status)

    def c13():
        accepted = accepted_task()
        for target in TaskStatus:
            assert raises(lambda t=target: transition(accepted, t)), target

    checks = {
        "defaults_created": c1,
        "title_constraints": c2,
        "frozen_model": c3,
        "extra_forbidden": c4,
        "happy_path": c5,
        "created_to_accepted_blocked": c6,
        "no_evidence_blocked": c7,
        "wrong_subject_evidence_blocked": c8,
        "failed_requires_reason": c9,
        "failure_and_recovery": c10,
        "retry_budget": c11,
        "string_target_typed": c12,
        "accepted_terminal": c13,
    }

    for name, fn in checks.items():
        check(name, fn)

    passed = sum(1 for item in results if item["pass"])
    for item in results:
        print(json.dumps(item))
    print(json.dumps({"summary": {"passed": passed, "total": len(results)}}))
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
