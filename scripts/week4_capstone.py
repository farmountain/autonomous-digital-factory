"""Week 4 capstone: goal -> defective plan -> repair -> refusal -> approval ->
interrupt -> resume -> verified effects, with the ledger as the proof.

Run: .venv/bin/python scripts/week4_capstone.py
"""

from __future__ import annotations

import os

# Experiments use the local identity fixture, not production identity.
os.environ.setdefault("ADF_TEST_IDENTITY", "1")

import json
import sys
import tempfile
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver

from adf.control.graph import PLANNER_CONTRACT_VERSION, ControlPlane, approval_for
from adf.control.ledger import EffectLedger
from adf.control.state import Phase, initial_state
from adf.planning.delta import canonical_plan_digest
from adf.planning.specification import FrozenSpecification


def _experiment():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import exp_plan_005

    return exp_plan_005


def build_specification() -> FrozenSpecification:
    return _experiment().SPEC


def valid_plan():
    return _experiment().plan()


def defective_plan():
    return _experiment().scenarios()[0].initial


def planner_factory():
    def planner(specification, attempt):
        return defective_plan() if attempt == 1 else valid_plan()

    return planner


def run_capstone(output: Path | None = None) -> dict:
    spec = build_specification()
    planner = planner_factory()
    digest = canonical_plan_digest(valid_plan())
    checks: list[dict] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        checks.append({"check": name, "passed": bool(condition), "detail": detail})

    # 1. A defective plan is repaired, then refused because nobody approved it.
    ledger = EffectLedger()
    cp = ControlPlane(spec, planner, ledger, max_retries=2)
    out = cp.build().invoke(
        initial_state("RUN-CAP-1", spec.digest, spec.goal.statement),
        {"recursion_limit": 30},
    )
    check("repair_then_refusal", out["phase"] == Phase.REFUSED.value, out["phase"])
    check("two_attempts_recorded", len(out["attempts"]) == 2)
    check("no_effects_without_approval", ledger.count() == 0, str(ledger.count()))
    check(
        "authorization_reason_is_explicit",
        "approval" in out["authorization"]["reason"],
        out["authorization"]["reason"],
    )
    refused_phase = out["phase"]

    # 2. Same run, approved, interrupted before execution (human boundary).
    checkpoint = Path(tempfile.mkstemp(suffix=".db")[1])
    ledger2 = EffectLedger()
    cp2 = ControlPlane(spec, planner, ledger2, max_retries=2)
    approval = approval_for("RUN-CAP-2", digest, spec.digest)

    with SqliteSaver.from_conn_string(str(checkpoint)) as saver:
        graph = cp2.build(checkpointer=saver, interrupt_before_execute=True)
        config = {"configurable": {"thread_id": "capstone"}, "recursion_limit": 30}

        paused = graph.invoke(
            initial_state(
                "RUN-CAP-2", spec.digest, spec.goal.statement, approval=approval
            ),
            config,
        )
        check("paused_at_authorized", paused["phase"] == Phase.AUTHORIZED.value)
        check("no_effects_before_resume", ledger2.count() == 0)

        resumed = graph.invoke(None, config)
        check("resumed_to_done", resumed["phase"] == Phase.DONE.value)
        check(
            "every_task_executed",
            len({result["task_id"] for result in resumed["results"]})
            == len(valid_plan().tasks),
        )
        check("effects_recorded_once", ledger2.count() == len(valid_plan().tasks))

        # 3. Replay the same authorized run: idempotent.
        before = ledger2.count()
        replay = graph.invoke(
            initial_state(
                "RUN-CAP-2",
                spec.digest,
                spec.goal.statement,
                approval=approval_for("RUN-CAP-2", digest, spec.digest),
            ),
            {"configurable": {"thread_id": "capstone-replay"}, "recursion_limit": 30},
        )
        check("replay_duplicates_nothing", ledger2.count() == before)
        check(
            "replay_reports_existing_effects",
            all(result["created"] is False for result in replay["results"]),
        )

    checkpoint.unlink(missing_ok=True)
    report = {
        "run": "WEEK4-CAPSTONE",
        "planner_contract": PLANNER_CONTRACT_VERSION,
        "spec_digest": spec.digest,
        "accepted_plan_digest": digest,
        "refused_phase": refused_phase,
        "resumed_phase": resumed["phase"],
        "tasks": [task.id for task in valid_plan().tasks],
        "effects": [
            {"task_id": entry["task_id"], "key": entry["key"]}
            for entry in ledger2.entries()
        ],
        "transitions": resumed["transitions"],
        "checks": checks,
        "passed": all(item["passed"] for item in checks),
    }

    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2) + "\n")

    return report


def main() -> int:
    report = run_capstone(Path("evidence/week4/capstone.json"))

    for item in report["checks"]:
        print(
            f"{'ok  ' if item['passed'] else 'FAIL'} {item['check']}: {item['detail']}"
        )

    print("refused phase:", report["refused_phase"])
    print("resumed phase:", report["resumed_phase"])
    print("effects:", len(report["effects"]))
    print("overall:", "PASS" if report["passed"] else "FAIL")

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
