"""Crash-recoverable multi-tenant factory round (W7-G14).

Progress is checkpointed after every job. On resume, completed jobs are skipped
and their ledger events are not re-emitted, so recovery does not duplicate an
external effect.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from adf.tenants.factory import MultiTenantFactory


@dataclass
class FactoryCheckpoint:
    completed: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)
    ledger_events: list[str] = field(default_factory=list)
    round_number: int = 0

    def save(self, path: Path) -> None:
        path.write_text(
            json.dumps(self.__dict__, indent=2, sort_keys=True), encoding="utf-8"
        )

    @classmethod
    def load(cls, path: Path) -> FactoryCheckpoint:
        if not path.is_file():
            return cls()
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            completed=list(data.get("completed", [])),
            failed=dict(data.get("failed", {})),
            ledger_events=list(data.get("ledger_events", [])),
            round_number=int(data.get("round_number", 0)),
        )


def run_recoverable(
    factory: MultiTenantFactory,
    checkpoint_path: Path,
    *,
    now: float = 0.0,
    max_jobs: int | None = None,
) -> FactoryCheckpoint:
    checkpoint = FactoryCheckpoint.load(checkpoint_path)
    checkpoint.round_number += 1
    completed = set(checkpoint.completed)
    # Re-admit jobs that were interrupted in the previous process.
    for job in factory.scheduler.jobs.values():
        if job.job_id not in completed and job.status == "RUNNING":
            job.status = "PENDING"
    processed_this_round = 0
    admitted_before = len(factory.scheduler.admitted_order)
    factory.scheduler.schedule()
    admitted_now = factory.scheduler.admitted_order[admitted_before:]
    for job_id in admitted_now:
        if job_id in completed:
            continue
        if max_jobs is not None and processed_this_round >= max_jobs:
            checkpoint.save(checkpoint_path)
            return checkpoint
        job = factory.scheduler.jobs[job_id]
        try:
            factory.worker(job)
            checkpoint.completed.append(job_id)
            checkpoint.ledger_events.append(f"{job_id}:attempt")
        except Exception as error:  # noqa: BLE001 - recorded and resumable
            checkpoint.failed[job_id] = str(error)
        processed_this_round += 1
        checkpoint.save(checkpoint_path)
    checkpoint.save(checkpoint_path)
    return checkpoint
