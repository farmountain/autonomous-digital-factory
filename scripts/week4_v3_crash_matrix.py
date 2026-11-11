"""W4-V3 crash matrix: eight crash boundaries, durable restart each time.

.venv/bin/python scripts/week4_v3_crash_matrix.py
"""

from __future__ import annotations

import os

# Experiments use the local identity fixture, not production identity.
os.environ.setdefault("ADF_TEST_IDENTITY", "1")

import json
import tempfile
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from week4_capstone import build_specification, valid_plan

from adf.control.crash import CrashPlan, InjectedCrash
from adf.control.graph import ControlPlane, approval_for
from adf.control.ledger import EffectLedger, idempotency_key
from adf.control.state import Phase, initial_state
from adf.planning.delta import canonical_plan_digest

OUTPUT = Path("evidence/week4/v3")
SPEC = build_specification()
DIGEST = canonical_plan_digest(valid_plan())
TASKS = [task.id for task in valid_plan().tasks]


def run_phase(
    directory: Path,
    thread: str,
    run_id: str,
    crash: CrashPlan | None,
    steps=None,
    resume: bool = False,
) -> dict:
    ledger = EffectLedger(directory / "ledger.db")
    cp = ControlPlane(
        SPEC,
        lambda specification, attempt: valid_plan(),
        ledger,
        crash_plan=crash,
        steps_by_task=steps,
    )
    config = {"configurable": {"thread_id": thread}, "recursion_limit": 30}

    with SqliteSaver.from_conn_string(str(directory / "cp.db")) as saver:
        graph = cp.build(checkpointer=saver)
        payload = (
            None
            if resume
            else initial_state(
                run_id,
                SPEC.digest,
                SPEC.goal.statement,
                approval=approval_for(run_id, DIGEST, SPEC.digest),
            )
        )
        out = graph.invoke(payload, config)

    ledger.close()
    return out


def inspect(directory: Path, run_id: str) -> dict:
    ledger = EffectLedger(directory / "ledger.db")
    try:
        return {
            "confirmed": sum(
                ledger.is_confirmed(idempotency_key(run_id, task, DIGEST))
                for task in TASKS
            ),
            "sink_steps": {
                task: ledger.sink_step_count(idempotency_key(run_id, task, DIGEST))
                for task in TASKS
            },
            "effects": len(ledger.entries()),
        }
    finally:
        ledger.close()


def scenario(
    name: str,
    crash: CrashPlan | None,
    steps=None,
    task: str | None = None,
    seed_sink: bool = False,
) -> dict:
    directory = Path(tempfile.mkdtemp(prefix=f"v3-{name}-"))
    run_id = f"RUN-{name}"
    thread = f"thread-{name}"
    record = {"id": name, "crash_point": crash.at if crash else None, "task": task}

    if seed_sink:
        ledger = EffectLedger(directory / "ledger.db")
        ledger.apply_step(idempotency_key(run_id, "T1", DIGEST), 1)
        ledger.close()

    try:
        run_phase(directory, thread, run_id, crash, steps)
    except InjectedCrash as error:
        record["crash_raised"] = True
        record["crash_message"] = str(error)
    else:
        record["crash_raised"] = False

    record["before_resume"] = inspect(directory, run_id)

    out = run_phase(directory, thread, run_id, None, steps, resume=True)

    record["after_resume"] = inspect(directory, run_id)
    record["final_phase"] = out["phase"]
    record["recovery_events"] = out.get("recovery", [])
    record["task_statuses"] = {
        result["task_id"]: result["status"] for result in out.get("results", [])
    }
    record["duplicate_effects"] = record["after_resume"]["effects"] != len(TASKS)
    record["passed"] = (
        out["phase"] == Phase.DONE.value
        and record["after_resume"]["effects"] == len(TASKS)
        and not record["duplicate_effects"]
    )
    return record


def main() -> int:
    rows = [
        scenario(
            "V3-01-before-task", CrashPlan("before_task", task_id="T1"), task="T1"
        ),
        scenario(
            "V3-02-before-effect", CrashPlan("before_effect", task_id="T1"), task="T1"
        ),
        scenario(
            "V3-03-after-effect-before-ledger",
            CrashPlan("after_effect_before_ledger", task_id="T1"),
            task="T1",
        ),
        scenario(
            "V3-04-after-ledger-before-checkpoint",
            CrashPlan("after_ledger_before_checkpoint", task_id="T1"),
            task="T1",
        ),
        scenario(
            "V3-05-between-tasks",
            CrashPlan("between_tasks", task_id="T1"),
            task="T1",
        ),
        scenario(
            "V3-06-mid-multi-step",
            CrashPlan("during_multi_step", task_id="T2"),
            steps={"T2": 3},
            task="T2",
        ),
        scenario("V3-07-before-final-verify", CrashPlan("before_final_verify")),
        scenario(
            "V3-08-during-recovery",
            CrashPlan("during_recovery", task_id="T1"),
            task="T1",
            seed_sink=True,
        ),
    ]

    payload = {
        "experiment": "W4-V3",
        "spec_digest": SPEC.digest,
        "plan_digest": DIGEST,
        "tasks": TASKS,
        "scenarios": rows,
        "passed": all(row["passed"] for row in rows),
    }

    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "crash-matrix.json").write_text(json.dumps(payload, indent=2) + "\n")

    for row in rows:
        print(
            f"{row['id']:<32} crash={row['crash_raised']!s:<5} "
            f"before={row['before_resume']['confirmed']}/"
            f"{row['before_resume']['effects']} "
            f"after={row['after_resume']['confirmed']}/"
            f"{row['after_resume']['effects']} "
            f"phase={row['final_phase']} passed={row['passed']}"
        )

    return 0 if payload["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
