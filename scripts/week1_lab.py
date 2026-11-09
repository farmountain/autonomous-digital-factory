"""Week 1 final lab: drive one real task through the full state machine.

Run from the repository root:

    .venv/bin/python scripts/week1_lab.py
"""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from adf.core.state_machine import transition_task
from adf.models.evidence import Evidence, EvidenceResult, EvidenceType
from adf.models.task import Task, TaskStatus

OUTPUT = Path("docs/evidence/06-week1-lab-task.json")


def main() -> None:

    task = Task(
        title="Build Expense Management API",
        description="Build an API for employee expense submissions.",
        acceptance_criteria=(
            "Employee can submit expense",
            "Manager can approve expense",
            "Finance can verify expense",
            "All operations are auditable",
        ),
    )

    print("Initial:", task.status)

    for target in (
        TaskStatus.PLANNED,
        TaskStatus.READY,
        TaskStatus.EXECUTING,
        TaskStatus.VERIFYING,
    ):
        task = transition_task(task, target)
        print(f"-> {task.status}")

    payload = {
        "subject_id": str(task.id),
        "evidence_type": EvidenceType.UNIT_TEST.value,
        "result": EvidenceResult.PASS.value,
        "executor": "adf-test-runner",
        "observed_at": datetime.now(timezone.utc).isoformat(),
    }

    # Content digest only. It is NOT a signature and proves nothing about who
    # ran the tests -- see ADR-002.
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode("utf-8")
    ).hexdigest()

    evidence = Evidence(
        subject_id=task.id,
        evidence_type=EvidenceType.UNIT_TEST,
        result=EvidenceResult.PASS,
        executor="adf-test-runner",
        integrity_hash=digest,
    )

    task = transition_task(
        task,
        TaskStatus.ACCEPTED,
        evidence=[evidence],
    )

    print("Final:", task.status)
    print("Task ID:", task.id)
    print("Evidence ID:", evidence.id)
    print("Evidence digest:", digest, "(content only, unsigned)")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(
            {
                "task": json.loads(task.model_dump_json()),
                "evidence": json.loads(evidence.model_dump_json()),
            },
            indent=2,
        )
        + "\n"
    )
    print("Record written:", OUTPUT)


if __name__ == "__main__":
    main()
