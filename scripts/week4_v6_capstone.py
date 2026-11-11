"""W4-V6 capstone: live planner -> verifier -> approval -> effects -> verification.

Runs four things:
1. the key-expiry ambiguity case (applied, response lost, key expired, restart);
2. a live planner run that pauses for approval and executes against a provider;
3. a live planner run that must repair a defect before approval;
4. a checkpoint resume after authorization, with effects applied exactly once.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

os.environ.setdefault("ADF_TEST_IDENTITY", "1")

from langgraph.checkpoint.sqlite import SqliteSaver  # noqa: E402
from week4_capstone import build_specification, valid_plan  # noqa: E402

from adf.control.effect import EffectExecutor, EffectState, EffectVerifier  # noqa: E402
from adf.control.faults import FaultMode, FaultyProvider  # noqa: E402
from adf.control.graph import ControlPlane, approval_for  # noqa: E402
from adf.control.ledger import EffectLedger, idempotency_key  # noqa: E402
from adf.control.live_model import ClaudeCLIClient  # noqa: E402
from adf.control.planner import LivePlanner  # noqa: E402
from adf.control.provider import SqliteProviderAdapter  # noqa: E402
from adf.control.state import Phase, initial_state  # noqa: E402
from adf.planning.delta import canonical_plan_digest  # noqa: E402

OUTPUT = Path("evidence/week4/v6")
SPEC = build_specification()
RUN = "RUN-V6"
MODEL = os.environ.get("ADF_PLANNER_MODEL", "deepseek-flash")


def key_expiry_case() -> dict:
    directory = Path(tempfile.mkdtemp(prefix="v6-expiry-"))
    inner = SqliteProviderAdapter(directory / "provider.db")
    ledger = EffectLedger(directory / "ledger.db")
    digest = canonical_plan_digest(valid_plan())

    class AppliedLostUnqueryable(FaultyProvider):
        def query(self, key):
            from adf.control.provider import ProviderUnavailable

            raise ProviderUnavailable("query down")

    first = EffectExecutor(
        AppliedLostUnqueryable(inner, FaultMode.TIMEOUT_AFTER_COMMIT), ledger
    ).execute(RUN, "T1", digest, {"title": "T1"})

    expired = FaultyProvider(inner, FaultMode.KEY_EXPIRED)
    second = EffectExecutor(expired, ledger).execute(RUN, "T1", digest, {"title": "T1"})
    key = idempotency_key(RUN, "T1", digest)

    return {
        "case": "applied-lost-expired-restart",
        "first_state": first.state.value,
        "second_state": second.state.value,
        "provider_effects": inner.effect_count(),
        "second_phase_submit_calls": expired.submit_calls,
        "transitions": [row["to_state"] for row in ledger.effect_transitions(key)],
        "passed": (
            first.state is EffectState.RECONCILIATION_REQUIRED
            and second.state is EffectState.RECONCILIATION_REQUIRED
            and inner.effect_count() == 1
            and expired.submit_calls == 0
        ),
    }


def live_run(name: str, instruction: str, crash_before_execute: bool = False) -> dict:
    directory = Path(tempfile.mkdtemp(prefix=f"v6-{name}-"))
    provider = SqliteProviderAdapter(directory / "provider.db")
    ledger = EffectLedger(directory / "ledger.db")
    planner = LivePlanner(
        ClaudeCLIClient(timeout=180), model=MODEL, instruction=instruction
    )
    cp = ControlPlane(
        SPEC,
        planner,
        ledger,
        effects=EffectExecutor(provider, ledger),
        effect_verifier=EffectVerifier(provider, ledger),
    )
    config = {"configurable": {"thread_id": name}, "recursion_limit": 40}

    with SqliteSaver.from_conn_string(str(directory / "cp.db")) as saver:
        graph = cp.build(
            checkpointer=saver,
            interrupt_before_authorize=True,
            interrupt_before_execute=crash_before_execute,
        )
        paused = graph.invoke(
            initial_state(
                f"{RUN}-{name}", SPEC.digest, SPEC.goal.statement, max_retries=2
            ),
            config,
        )
        approved_digest = paused.get("plan_digest")
        approve = approval_for(f"{RUN}-{name}", approved_digest, SPEC.digest)
        graph.update_state(config, {"approval": approve.model_dump(mode="json")})

        if crash_before_execute:
            paused = graph.invoke(None, config)  # authorize only
            effects_before = provider.effect_count()
            resumed = graph.invoke(None, config)
        else:
            effects_before = 0
            resumed = graph.invoke(None, config)

    executed = {entry["task_id"] for entry in resumed.get("results", [])}
    attempts = resumed.get("attempts", [])

    return {
        "case": name,
        "phase": resumed.get("phase"),
        "paused_phase": paused.get("phase"),
        "authorized": resumed.get("authorized"),
        "verifier_ok": (resumed.get("verification") or {}).get("ok"),
        "attempts": len(attempts),
        "issue_codes": [attempt.get("issue_codes") for attempt in attempts],
        "provider_effects": provider.effect_count(),
        "distinct_tasks": len(
            {entry["task_id"] for entry in resumed.get("results", [])}
        ),
        "crash_before_execute": crash_before_execute,
        "effects_before_resume": effects_before,
        "cost_usd": round(sum(a.get("cost_usd") or 0 for a in attempts), 6),
        "passed": (
            resumed.get("phase") == Phase.DONE.value
            and (resumed.get("verification") or {}).get("ok") is True
            and provider.effect_count() == len(executed)
            and len(executed) == len(resumed.get("results", []))
        ),
    }


def render(cases: list[dict]) -> list[str]:
    """One summary line per case, tolerant of the two case shapes."""
    lines = []

    for case in cases:
        phase = case.get("phase") or case.get("second_state")
        lines.append(
            f"{case['case']:<22} phase={phase!s:<24} "
            f"effects={case['provider_effects']} attempts={case.get('attempts')} "
            f"cost=${case.get('cost_usd') or 0:.4f} passed={case['passed']}"
        )

    return lines


def main() -> int:
    results = [key_expiry_case()]

    results.append(
        live_run(
            "live-valid",
            "Return a valid plan satisfying every frozen requirement and criterion.",
        )
    )
    results.append(
        live_run(
            "live-repair",
            "Include exactly one deliberate defect: task T1 must depend on T2 and "
            "T2 must depend on T1. Do not mention the defect.",
        )
    )
    results.append(
        live_run(
            "live-crash-resume",
            "Return a valid plan satisfying every frozen requirement and criterion.",
            crash_before_execute=True,
        )
    )

    summary = {
        "experiment": "W4-V6",
        "spec_digest": SPEC.digest,
        "model": MODEL,
        "cases": results,
        "passed": all(case["passed"] for case in results),
    }

    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "capstone.json").write_text(json.dumps(summary, indent=2) + "\n")

    for line in render(results):
        print(line)

    print("overall:", "PASS" if summary["passed"] else "FAIL")
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
