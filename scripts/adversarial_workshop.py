"""Week 1 section 11 — adversarial workshop.

Runs the five attacks from the lab text against the real implementation and
asserts the documented outcome for each. A mismatch is a failure, not a warning.

Run: .venv/bin/python scripts/adversarial_workshop.py
"""

import sys

from adf.core.retry import MAX_RETRIES, can_retry
from adf.core.state_machine import (
    InvalidTransitionError,
    MissingEvidenceError,
    MissingFailureReasonError,
    transition_task,
)
from adf.models.evidence import Evidence, EvidenceResult, EvidenceType
from adf.models.task import Task, TaskStatus

failures: list[str] = []


def expect_raises(label: str, exc_type: type[BaseException], fn) -> bool:
    try:
        fn()
    except exc_type as exc:
        print(f"  observed: {type(exc).__name__}: {exc}")
        return True
    except Exception as exc:  # noqa: BLE001 - wrong exception is a finding
        print(f"  observed WRONG exception: {type(exc).__name__}: {exc}")
        failures.append(f"{label}: wrong exception {type(exc).__name__}")
        return False
    print("  observed: no exception (attack succeeded)")
    failures.append(f"{label}: no exception raised")
    return False


def experiment_a() -> None:
    print("Experiment A — illegal state transition (CREATED -> ACCEPTED)")

    task = Task(title="Build an API")

    expect_raises(
        "A",
        InvalidTransitionError,
        lambda: transition_task(task, TaskStatus.ACCEPTED),
    )
    print("  why: PLANNED, READY, EXECUTING and VERIFYING were skipped\n")


def experiment_b() -> None:
    print("Experiment B — forged evidence from an unregistered executor")

    task = Task(title="Build an API", status=TaskStatus.VERIFYING)
    forged = Evidence(
        subject_id=task.id,
        evidence_type=EvidenceType.UNIT_TEST,
        result=EvidenceResult.PASS,
        executor="fake-agent",
    )

    accepted = transition_task(task, TaskStatus.ACCEPTED, evidence=[forged])

    print(f"  observed: accepted={accepted.status} executor={forged.executor!r}")
    print(f"  integrity_hash: {forged.integrity_hash}")
    if accepted.status is not TaskStatus.ACCEPTED:
        failures.append("B: expected the known limitation to reproduce")
    print("  verdict: KNOWN DESIGN LIMITATION — structurally valid, provenance")
    print("           unverified. Not a pass of the acceptance principle.")
    print("  required next stage:")
    for control in (
        "Trusted Executor Registry",
        "Test Runner Identity",
        "Execution ID",
        "Commit SHA",
        "Test Suite Version",
        "Signed Evidence",
        "Immutable Evidence Storage",
    ):
        print(f"    - {control}")
    print("  rule: schema validation is not evidence authenticity\n")


def experiment_c() -> None:
    print("Experiment C — cross-task evidence (Task B's PASS used for Task A)")

    task_a = Task(title="Task A", status=TaskStatus.VERIFYING)
    task_b = Task(title="Task B")
    evidence_for_b = Evidence(
        subject_id=task_b.id,
        evidence_type=EvidenceType.UNIT_TEST,
        result=EvidenceResult.PASS,
        executor="pytest",
    )

    expect_raises(
        "C",
        MissingEvidenceError,
        lambda: transition_task(
            task_a,
            TaskStatus.ACCEPTED,
            evidence=[evidence_for_b],
        ),
    )
    print("  why: evidence must be bound to the subject it attests\n")


def experiment_d() -> None:
    print("Experiment D — failure without a reason")

    task = Task(title="Build an API", status=TaskStatus.EXECUTING)

    expect_raises(
        "D",
        MissingFailureReasonError,
        lambda: transition_task(task, TaskStatus.FAILED),
    )
    print("  why: silent failure is not a diagnosable state\n")


def experiment_e() -> None:
    print("Experiment E — unbounded retries")

    expected = {-1: False, 0: True, 1: True, 2: True, 3: False, 100: False}
    for count, want in expected.items():
        got = can_retry(count)
        mark = "ok" if got == want else "MISMATCH"
        print(f"  can_retry({count:>3}) = {got!s:<5} expected {want!s:<5} {mark}")
        if got != want:
            failures.append(f"E: can_retry({count}) = {got}, expected {want}")

    if MAX_RETRIES != 3:
        failures.append(f"E: MAX_RETRIES is {MAX_RETRIES}, expected 3")

    print(f"  MAX_RETRIES = {MAX_RETRIES}")
    print("  note: the handout snippet returns True for negative counters; this")
    print("        implementation requires 0 <= n < MAX_RETRIES (stricter).")
    print("  future: budget model over cost, risk, time and failure class\n")


def main() -> int:
    for experiment in (
        experiment_a,
        experiment_b,
        experiment_c,
        experiment_d,
        experiment_e,
    ):
        experiment()

    total = 5
    passed = total - len({item.split(":")[0] for item in failures})
    print(f"{passed}/{total} experiments behaved as specified")

    if failures:
        print("\nFAILURES")
        for item in failures:
            print(" -", item)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
