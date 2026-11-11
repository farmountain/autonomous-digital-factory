"""Standing provenance baseline: three attempts of one task, history preserved.

Attempt 1 passes, attempt 2 fails (deliberate), attempt 3 passes. Each attempt
gets its own execution id and evidence id, and every record carries the same
subject commit. This is a fixed experimental fixture, not a retry policy:
operational retries are decided by failure category, risk and budget
(`adf.harness.recovery.RetryPolicy`).
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from adf.harness.evidence import execute_verification
from adf.harness.execution import (
    ExecutionStatus,
    create_execution,
    transition_execution,
)
from adf.harness.recovery import RetryPolicy, classify_failure, should_retry


def git_commit() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False
    )
    return result.stdout.strip() or "unknown"


def policy_digest() -> str:
    result = subprocess.run(
        ["python", "scripts/guard_command.py", "--policy-digest"],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        return json.loads(result.stdout)["digest"]
    except (json.JSONDecodeError, KeyError):
        return "unknown"


def failing_command() -> list[str]:
    return ["python", "-c", "raise SystemExit(2)"]


def passing_command() -> list[str]:
    return ["python", "-m", "pytest", "tests/test_artifact.py", "-q"]


def run_attempts(task_id: str, output: Path) -> dict:
    subject_commit = git_commit()
    digest = policy_digest()
    policy = RetryPolicy(max_attempts=3)
    attempts = []
    output.mkdir(parents=True, exist_ok=True)

    for number in range(1, 4):
        record = create_execution(task_id)
        for step in (
            ExecutionStatus.AUTHORIZED,
            ExecutionStatus.EXECUTING,
            ExecutionStatus.VERIFYING,
        ):
            record = transition_execution(record, step)

        command = failing_command() if number == 2 else passing_command()
        criterion = "AC-W3-003" if number == 2 else "AC-W3-002"
        evidence = execute_verification(
            command, task_id=task_id, output_dir=output, criterion_id=criterion
        )

        if evidence.status == "PASSED":
            record = transition_execution(record, ExecutionStatus.VERIFIED)
            record = transition_execution(
                record, ExecutionStatus.ACCEPTED, evidence=[evidence]
            )
            action = "accepted"
        else:
            category = classify_failure(evidence.stderr or evidence.stdout or "failed")
            record = transition_execution(
                record,
                ExecutionStatus.FAILED,
                failure_reason=f"exit {evidence.exit_code} ({category})",
            )
            record = transition_execution(record, ExecutionStatus.RECOVERY)
            retryable = should_retry(category, number, policy)
            action = f"classified {category}, retryable={retryable}"
            record = transition_execution(record, ExecutionStatus.REPLANNING)

        execution_file = output / "executions" / f"{record.execution_id}.json"
        execution_file.parent.mkdir(parents=True, exist_ok=True)
        execution_file.write_text(
            json.dumps(
                {
                    "execution": json.loads(record.model_dump_json()),
                    "attempt": number,
                    "subject_commit": subject_commit,
                    "harness_commit": subject_commit,
                    "policy_version": "2.0.0",
                    "policy_digest": digest,
                    "evidence_id": evidence.evidence_id,
                    "evidence_status": evidence.status,
                    "action": action,
                },
                indent=2,
            )
        )

        attempts.append(
            {
                "attempt": number,
                "execution_id": record.execution_id,
                "final_status": str(record.status),
                "evidence_id": evidence.evidence_id,
                "evidence_status": evidence.status,
                "exit_code": evidence.exit_code,
                "action": action,
            }
        )

    provenance = {
        "task_id": task_id,
        "subject_commit": subject_commit,
        "harness_commit": subject_commit,
        "policy_version": "2.0.0",
        "policy_digest": digest,
        "evidence_commit": None,
        "attempts": attempts,
        "execution_ids_distinct": len({a["execution_id"] for a in attempts}) == 3,
        "evidence_ids_distinct": len({a["evidence_id"] for a in attempts}) == 3,
    }
    (output / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")

    return provenance


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", default="ADF-W3-001")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)

    provenance = run_attempts(args.task, args.output)
    print(json.dumps(provenance, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
