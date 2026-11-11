"""W4-V6 evidence completion: every mandatory scenario, fully traced.

The three live planner runs are re-executed because the v1 harness discarded
their plan, approval, task and effect identifiers: traceability cannot be
reconstructed after the fact. Every other scenario is a local fixture and costs
nothing.

The verdict is derived, not asserted: `evaluate()` fails when a mandatory
scenario is missing, a refusal produces an effect, an unknown outcome reaches
DONE, evidence is missing, or a digest does not match its run.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from datetime import UTC, datetime, timedelta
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
from adf.control.provider import (  # noqa: E402
    ProviderCapabilities,
    QueryState,
    SqliteProviderAdapter,
    SubmitStatus,
)
from adf.control.state import Phase, initial_state  # noqa: E402
from adf.planning.delta import canonical_plan_digest  # noqa: E402

OUTPUT = Path("evidence/week4/v6")
RUNS = OUTPUT / "runs"
SPEC = build_specification()
MODEL = os.environ.get("ADF_PLANNER_MODEL", "deepseek-flash")

REQUIRED = (
    "live_valid",
    "live_repair",
    "live_crash_resume",
    "approval_refusal",
    "approval_replay",
    "expired_approval",
    "provider_response_lost",
    "provider_outcome_unknown",
    "query_unavailable",
    "expired_key_after_applied_effect",
    "mid_task_recovery_regression",
)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def approval_digest(evidence) -> str:
    return sha256_text(evidence.binding_payload())


def write_json(path: Path, payload: dict) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    path.write_text(text)
    return sha256_text(text)


def trace(run_id, plan_digest, approval, ledger, results, verification, refs) -> dict:
    """Everything a reviewer needs to walk spec -> plan -> approval -> effect."""
    tasks = []

    for result in results:
        task_id = result["task_id"]
        task_rows = [
            row for row in ledger.transitions(run_id) if row["task_id"] == task_id
        ]
        key = idempotency_key(run_id, task_id, plan_digest)
        effect = ledger.get_effect(key)
        effect_rows = ledger.effect_transitions(key)
        tasks.append(
            {
                "task_id": task_id,
                "status": result["status"],
                "task_transition_ids": [f"{task_id}#{row['seq']}" for row in task_rows],
                "task_transitions": task_rows,
                "effect_idempotency_key": key,
                "effect": effect,
                "effect_transition_ids": [f"{key}#{row['seq']}" for row in effect_rows],
                "effect_transitions": effect_rows,
                "provider_outcome": (effect or {}).get("state"),
            }
        )

    return {
        "run_id": run_id,
        "spec_digest": SPEC.digest,
        "plan_digest": plan_digest,
        "approval_id": approval.approval_id,
        "approval_digest": approval_digest(approval),
        "approval_binding": {
            "run_id": approval.run_id,
            "plan_digest": approval.plan_digest,
            "specification_digest": approval.specification_digest,
            "decision": approval.decision,
            "scope": approval.approval_scope,
            "policy_version": approval.policy_version,
            "expires_at": approval.expires_at,
        },
        "tasks": tasks,
        "verification": verification,
        "verification_evidence_ref": refs["verification"],
        "plan_evidence_ref": refs["plan"],
    }


def run_live(name: str, instruction: str, crash_before_execute: bool = False) -> dict:
    if "--reuse-live" in sys.argv:
        raise RuntimeError(
            "--reuse-live was requested but live execution was attempted"
        )

    directory = Path(tempfile.mkdtemp(prefix=f"v6x-{name}-"))
    provider = SqliteProviderAdapter(directory / "provider.db")
    ledger = EffectLedger(directory / "ledger.db")
    planner = LivePlanner(
        ClaudeCLIClient(timeout=180), model=MODEL, instruction=instruction
    )
    run_id = f"RUN-V6-{name.upper()}"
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
            initial_state(run_id, SPEC.digest, SPEC.goal.statement, max_retries=2),
            config,
        )
        plan_digest = paused["plan_digest"]
        plan = paused["plan"]
        approval = approval_for(run_id, plan_digest, SPEC.digest)
        graph.update_state(config, {"approval": approval.model_dump(mode="json")})

        if crash_before_execute:
            graph.invoke(None, config)  # authorize only
            effects_before = provider.effect_count()
            final = graph.invoke(None, config)
        else:
            effects_before = 0
            final = graph.invoke(None, config)

    attempts = final.get("attempts", [])
    results = final.get("results", [])
    verification = final.get("verification") or {}

    refs = {
        "plan": str(RUNS / name / "plan.json"),
        "verification": str(RUNS / name / "verification.json"),
    }
    write_json(Path(refs["plan"]), plan)
    write_json(Path(refs["verification"]), verification)

    trace_entry = trace(
        run_id, plan_digest, approval, ledger, results, verification, refs
    )
    write_json(RUNS / name / "trace.json", trace_entry)

    executed = len({result["task_id"] for result in results})
    return {
        "passed": (
            final.get("phase") == Phase.DONE.value
            and verification.get("ok") is True
            and provider.effect_count() == executed
            and executed == len(results)
            and all(task["task_transition_ids"] for task in trace_entry["tasks"])
            and all(task["provider_outcome"] for task in trace_entry["tasks"])
        ),
        "phase": final.get("phase"),
        "authorized": final.get("authorized"),
        "verifier_ok": verification.get("ok"),
        "attempts": len(attempts),
        "issue_codes": [attempt.get("issue_codes") for attempt in attempts],
        "provider_effects": provider.effect_count(),
        "distinct_tasks": executed,
        "effects_before_resume": effects_before,
        "crash_before_execute": crash_before_execute,
        "cost_usd": round(sum(a.get("cost_usd") or 0 for a in attempts), 6),
        "trace": trace_entry,
    }


def controlled_run(name: str, approval, mode=None, run_id: str | None = None):
    """One controlled graph run. Returns (run_id, provider, ledger, final state)."""
    directory = Path(tempfile.mkdtemp(prefix=f"v6x-{name}-"))
    provider = SqliteProviderAdapter(directory / "provider.db")
    ledger = EffectLedger(directory / "ledger.db")
    wrapped = FaultyProvider(provider, mode) if mode else provider
    run_id = run_id or f"RUN-V6-{name.upper()}"
    cp = ControlPlane(
        SPEC,
        lambda spec, attempt: valid_plan(),
        ledger,
        effects=EffectExecutor(wrapped, ledger),
        effect_verifier=EffectVerifier(wrapped, ledger),
    )
    config = {"configurable": {"thread_id": name}, "recursion_limit": 40}

    with SqliteSaver.from_conn_string(str(directory / "cp.db")) as saver:
        graph = cp.build(checkpointer=saver)
        state = initial_state(
            run_id, SPEC.digest, SPEC.goal.statement, approval=approval
        )
        final = graph.invoke(state, config)

    return run_id, provider, ledger, final


class ScriptedProvider:
    name = "scripted"
    capabilities = ProviderCapabilities(
        supports_idempotency_key=True, supports_outcome_query=True
    )

    def __init__(self, submits, queries=None):
        self.submits = list(submits)
        self.queries = list(queries or [])
        self.submit_calls = 0
        self.query_calls = 0

    def submit(self, key, fingerprint, payload):
        from adf.control.provider import ProviderReceipt

        self.submit_calls += 1
        status = self.submits.pop(0) if self.submits else SubmitStatus.TIMEOUT
        return ProviderReceipt(status=status, fingerprint=fingerprint)

    def query(self, key):
        from adf.control.provider import ProviderState

        self.query_calls += 1
        state = self.queries.pop(0) if self.queries else QueryState.NOT_EXECUTED
        return ProviderState(state=state)


def scenario_approval_refusal() -> dict:
    run_id = "RUN-V6-APPROVAL-REFUSAL"
    approval = approval_for(run_id, canonical_plan_digest(valid_plan()), SPEC.digest)
    refusal = approval.model_copy(update={"decision": "REFUSED"})

    _, provider, _, final = controlled_run("approval-refusal", refusal)

    return {
        "passed": final.get("phase") == Phase.REFUSED.value
        and provider.effect_count() == 0,
        "phase": final.get("phase"),
        "provider_effects": provider.effect_count(),
        "authorization": final.get("authorization"),
        "approval_id": refusal.approval_id,
        "approval_digest": approval_digest(refusal),
    }


def scenario_expired_approval() -> dict:
    run_id = "RUN-V6-EXPIRED-APPROVAL"
    approval = approval_for(run_id, canonical_plan_digest(valid_plan()), SPEC.digest)
    past = (datetime.now(UTC) - timedelta(minutes=5)).isoformat()
    expired = approval.model_copy(update={"expires_at": past})

    _, provider, _, final = controlled_run("expired-approval", expired)

    return {
        "passed": final.get("phase") == Phase.REFUSED.value
        and provider.effect_count() == 0,
        "phase": final.get("phase"),
        "provider_effects": provider.effect_count(),
        "authorization": final.get("authorization"),
        "approval_id": expired.approval_id,
        "approval_digest": approval_digest(expired),
    }


def scenario_approval_replay() -> dict:
    """A completed run's approval cannot authorize a different run."""
    plan_digest = canonical_plan_digest(valid_plan())
    source_run = "RUN-V6-APPROVAL-REPLAY-SOURCE"
    approval = approval_for(source_run, plan_digest, SPEC.digest)

    source_id, source_provider, _, source_final = controlled_run(
        "approval-replay-source", approval, run_id=source_run
    )
    source_effects = source_provider.effect_count()

    replay_id, replay_provider, _, replay_final = controlled_run(
        "approval-replay-target", approval
    )

    return {
        "passed": (
            source_final.get("phase") == Phase.DONE.value
            and source_effects > 0
            and replay_final.get("phase") == Phase.REFUSED.value
            and replay_provider.effect_count() == 0
        ),
        "source_run": source_id,
        "source_phase": source_final.get("phase"),
        "source_effects": source_effects,
        "replay_run": replay_id,
        "replay_phase": replay_final.get("phase"),
        "replay_effects": replay_provider.effect_count(),
        "replay_authorization": replay_final.get("authorization"),
        "approval_id": approval.approval_id,
        "approval_digest": approval_digest(approval),
    }


def effect_case(name: str, provider, ledger, retries: int = 1) -> dict:
    run_id = f"RUN-V6-{name.upper()}"
    plan_digest = canonical_plan_digest(valid_plan())
    record = EffectExecutor(provider, ledger, max_retries=retries).execute(
        run_id, "T1", plan_digest, {"title": "Task T1", "hours": 2.0}
    )
    key = idempotency_key(run_id, "T1", plan_digest)

    return {
        "run_id": run_id,
        "plan_digest": plan_digest,
        "state": record.state,
        "key": key,
        "transitions": ledger.effect_transitions(key),
        "record": ledger.get_effect(key),
    }


def scenario_provider_response_lost() -> dict:
    directory = Path(tempfile.mkdtemp(prefix="v6x-lost-"))
    inner = SqliteProviderAdapter(directory / "provider.db")
    ledger = EffectLedger(directory / "ledger.db")
    provider = FaultyProvider(inner, FaultMode.TIMEOUT_AFTER_COMMIT)

    result = effect_case("provider-response-lost", provider, ledger)

    return {
        "passed": result["state"] is EffectState.RECONCILED
        and inner.effect_count() == 1
        and provider.submit_calls == 1,
        "state": result["state"].value,
        "provider_effects": inner.effect_count(),
        "submit_calls": provider.submit_calls,
        "query_calls": provider.query_calls,
        "transitions": [row["to_state"] for row in result["transitions"]],
    }


def scenario_provider_outcome_unknown() -> dict:
    plan_digest = canonical_plan_digest(valid_plan())
    run_id = "RUN-V6-PROVIDER-OUTCOME-UNKNOWN"
    directory = Path(tempfile.mkdtemp(prefix="v6x-unknown-"))
    inner = SqliteProviderAdapter(directory / "provider.db")
    ledger = EffectLedger(directory / "ledger.db")
    provider = FaultyProvider(inner, FaultMode.QUERY_UNKNOWN)
    cp = ControlPlane(
        SPEC,
        lambda spec, attempt: valid_plan(),
        ledger,
        effects=EffectExecutor(provider, ledger),
        effect_verifier=EffectVerifier(provider, ledger),
    )

    with SqliteSaver.from_conn_string(str(directory / "cp.db")) as saver:
        graph = cp.build(checkpointer=saver)
        final = graph.invoke(
            initial_state(
                run_id,
                SPEC.digest,
                SPEC.goal.statement,
                approval=approval_for(run_id, plan_digest, SPEC.digest),
            ),
            {"configurable": {"thread_id": "unknown"}, "recursion_limit": 40},
        )

    return {
        "passed": final.get("phase") != Phase.DONE.value
        and final.get("phase") in {Phase.OUTCOME_UNKNOWN.value, Phase.FAILED.value}
        and inner.effect_count() <= 1,
        "phase": final.get("phase"),
        "provider_effects": inner.effect_count(),
        "error": final.get("error"),
    }


def scenario_query_unavailable() -> dict:
    directory = Path(tempfile.mkdtemp(prefix="v6x-query-down-"))
    inner = SqliteProviderAdapter(directory / "provider.db")
    ledger = EffectLedger(directory / "ledger.db")

    class QueryDown(FaultyProvider):
        error = ""

        def query(self, key):
            from adf.control.provider import ProviderUnavailable

            type(self).error = "ProviderUnavailable: query down"
            raise ProviderUnavailable("query down")

    down = QueryDown(inner, FaultMode.TIMEOUT_AFTER_COMMIT)
    result = effect_case("query-unavailable", down, ledger)
    provider_state = down.error or "not queried"

    return {
        "passed": result["state"] is EffectState.RECONCILIATION_REQUIRED
        and down.submit_calls == 1
        and inner.effect_count() == 1,
        "state": result["state"].value,
        "provider_effects_total": inner.effect_count(),
        "submit_calls": down.submit_calls,
        "query_error": provider_state,
        "unresolved_reason": (
            "the provider applied the effect but its outcome cannot be read; "
            "success and failure are both unproven"
        ),
        "transitions": [row["to_state"] for row in result["transitions"]],
    }


def scenario_expired_key_after_applied() -> dict:
    """The provider applies the effect; the response is lost; the key expires.

    Two different observations are recorded separately and must not be confused:

    - runtime_query_outcome: what the recovery workflow itself could see. With an
      expired key the runtime query fails, so the control plane must stay in
      RECONCILIATION_REQUIRED;
    - diagnostic_provider_state: what a separate inspection of the provider
      database shows after the runtime has stopped. It says EXECUTED, which is
      evidence that the effect happened, not an answer the runtime received.
    """
    directory = Path(tempfile.mkdtemp(prefix="v6x-expiry-"))
    inner = SqliteProviderAdapter(directory / "provider.db")
    ledger = EffectLedger(directory / "ledger.db")
    plan_digest = canonical_plan_digest(valid_plan())
    run_id = "RUN-V6-EXPIRY"
    key = idempotency_key(run_id, "T1", plan_digest)

    class AppliedButUnqueryable(FaultyProvider):
        def query(self, lookup_key):
            from adf.control.provider import ProviderUnavailable

            raise ProviderUnavailable("query down")

    first = EffectExecutor(
        AppliedButUnqueryable(inner, FaultMode.TIMEOUT_AFTER_COMMIT), ledger
    ).execute(run_id, "T1", plan_digest, {"title": "Task T1", "hours": 2.0})
    effects_after_apply = inner.effect_count()
    ledger_before_restart = ledger.get_effect(key)

    class ExpiredProvider(FaultyProvider):
        runtime_query_error = ""
        runtime_query_answered = ""

        def query(self, lookup_key):
            try:
                result = super().query(lookup_key)
            except Exception as error:  # noqa: BLE001 - recorded as evidence
                type(self).runtime_query_error = f"{type(error).__name__}: {error}"
                raise
            type(self).runtime_query_answered = result.state.value
            return result

    expired = ExpiredProvider(inner, FaultMode.KEY_EXPIRED)
    second = EffectExecutor(expired, ledger).execute(
        run_id, "T1", plan_digest, {"title": "Task T1", "hours": 2.0}
    )
    effects_after_restart = inner.effect_count()

    # Diagnostic only: the runtime has stopped and its query interface failed.
    diagnostic_state = inner.query(key).state.value

    return {
        "passed": (
            first.state is EffectState.RECONCILIATION_REQUIRED
            and second.state is EffectState.RECONCILIATION_REQUIRED
            and effects_after_apply == 1
            and effects_after_restart == 1
            and expired.submit_calls == 0
            and bool(expired.runtime_query_error)
            and expired.runtime_query_answered == ""
            and diagnostic_state == "EXECUTED"
            and ledger_before_restart is not None
            and ledger_before_restart["state"]
            == EffectState.RECONCILIATION_REQUIRED.value
        ),
        "original_effect_key": key,
        "first_state": first.state.value,
        "state": second.state.value,
        "provider_effects_after_apply": effects_after_apply,
        "provider_effects_total": effects_after_restart,
        "additional_effects_during_recovery": (
            effects_after_restart - effects_after_apply
        ),
        "recovery_submit_calls": expired.submit_calls,
        "runtime_query_outcome": expired.runtime_query_error
        or expired.runtime_query_answered,
        "runtime_query_blocked": bool(expired.runtime_query_error),
        "diagnostic_only": True,
        "diagnostic_provider_state": diagnostic_state,
        "diagnostic_note": (
            "EXECUTED is read directly from the provider store after the runtime "
            "stopped; the runtime itself could not query an expired key"
        ),
        "ledger_effect_before_restart": ledger_before_restart,
        "transitions": [row["to_state"] for row in ledger.effect_transitions(key)],
    }


def scenario_mid_task_recovery() -> dict:
    path = Path("evidence/week4/v3/crash-matrix.json")
    payload = json.loads(path.read_text())
    cases = (
        payload.get("cases") or payload.get("results") or payload.get("scenarios") or []
    )
    passed_cases = [case for case in cases if case.get("passed") is True]

    return {
        "passed": path.exists() and len(passed_cases) == 8,
        "evidence_ref": str(path),
        "evidence_sha256": sha256_text(path.read_text()),
        "cases_recorded": len(cases),
        "cases_passed": len(passed_cases),
    }


def evaluate(payload: dict) -> list[str]:
    """Derive the verdict. Missing or contradictory evidence is a failure."""
    problems = []
    scenarios = payload.get("scenarios", {})

    for name in REQUIRED:
        scenario = scenarios.get(name)
        if scenario is None:
            problems.append(f"missing scenario: {name}")
            continue
        if scenario.get("passed") is not True:
            problems.append(f"scenario failed: {name}")

    if scenarios.get("approval_refusal", {}).get("provider_effects"):
        problems.append("approval refusal produced an effect")

    if scenarios.get("expired_approval", {}).get("provider_effects"):
        problems.append("expired approval produced an effect")

    if scenarios.get("approval_replay", {}).get("replay_effects"):
        problems.append("approval replay produced an effect")

    if scenarios.get("provider_outcome_unknown", {}).get("phase") == Phase.DONE.value:
        problems.append("unknown outcome reached DONE")

    expiry = scenarios.get("expired_key_after_applied_effect", {})
    if expiry.get("state") in {EffectState.FAILED.value, Phase.DONE.value}:
        problems.append("expired key reported as a clean failure or success")
    if expiry.get("state") != EffectState.RECONCILIATION_REQUIRED.value:
        problems.append("expired key did not stay in reconciliation")
    if expiry.get("provider_effects_total") != 1:
        problems.append("original applied effect disappeared from accounting")
    if expiry.get("additional_effects_during_recovery"):
        problems.append("recovery created an additional effect")
    if expiry.get("recovery_submit_calls"):
        problems.append("recovery resubmitted the effect")
    if expiry.get("diagnostic_only") is not True:
        problems.append("diagnostic provider state is not labelled diagnostic-only")
    if not expiry.get("runtime_query_blocked"):
        problems.append("runtime query was not blocked by the expired key")
    if (
        expiry.get("runtime_query_outcome") == "EXECUTED"
        and expiry.get("state") == EffectState.RECONCILIATION_REQUIRED.value
    ):
        problems.append(
            "runtime observed EXECUTED but stayed in reconciliation without explanation"
        )

    query_down = scenarios.get("query_unavailable", {})
    if query_down.get("provider_effects_total", 0) < 1:
        problems.append("query-unavailable case recorded no applied effect")
    if query_down.get("submit_calls", 0) > 1:
        problems.append("query-unavailable case retried blindly")
    if not query_down.get("query_error"):
        problems.append("query-unavailable case has no query failure evidence")

    if scenarios.get("provider_response_lost", {}).get("provider_effects") != 1:
        problems.append("lost response duplicated or lost the effect")

    for name in ("live_valid", "live_repair", "live_crash_resume"):
        trace = scenarios.get(name, {}).get("trace") or {}
        if trace.get("spec_digest") != payload.get("spec_digest"):
            problems.append(f"{name}: spec digest mismatch")
        if not trace.get("plan_digest"):
            problems.append(f"{name}: missing plan digest")
        if not trace.get("approval_digest") or not trace.get("approval_id"):
            problems.append(f"{name}: missing approval identity")
        binding = trace.get("approval_binding", {})
        if (
            binding.get("run_id") != trace.get("run_id")
            or binding.get("plan_digest") != trace.get("plan_digest")
            or binding.get("specification_digest") != trace.get("spec_digest")
        ):
            problems.append(f"{name}: approval binding mismatch")
        for task in trace.get("tasks", []):
            task_id = task.get("task_id")
            if not task.get("task_transition_ids"):
                problems.append(f"{name}/{task_id}: no transitions")
            if not task.get("effect_idempotency_key"):
                problems.append(f"{name}/{task_id}: no effect key")
            if not task.get("provider_outcome"):
                problems.append(f"{name}/{task_id}: no provider evidence")
            if not task.get("effect_transition_ids"):
                problems.append(f"{name}/{task_id}: no effect transitions")
        if not trace.get("tasks"):
            problems.append(f"{name}: no tasks recorded")
        ref = trace.get("verification_evidence_ref")
        if not ref:
            problems.append(f"{name}: no verification evidence ref")
        elif not Path(ref).exists():
            problems.append(f"{name}: verification evidence file missing")

    return problems


def render(scenarios: dict) -> list[str]:
    lines = []
    for name in REQUIRED:
        case = scenarios.get(name, {})
        phase = case.get("phase") or case.get("state") or case.get("cases_passed")
        lines.append(f"{name:<34} passed={case.get('passed')!s:<5} phase={phase}")
    return lines


def smoke() -> None:
    """Prove trace extraction works before any live spend."""
    plan_digest = canonical_plan_digest(valid_plan())
    run_id = "RUN-V6-SMOKE"
    approval = approval_for(run_id, plan_digest, SPEC.digest)
    _, provider, ledger, final = controlled_run("smoke", approval)
    refs = {"plan": "smoke-plan.json", "verification": "smoke-verification.json"}
    trace_entry = trace(
        run_id,
        plan_digest,
        approval,
        ledger,
        final.get("results", []),
        final.get("verification") or {},
        refs,
    )
    assert trace_entry["tasks"], "smoke run produced no traced tasks"
    assert all(task["effect_transition_ids"] for task in trace_entry["tasks"])
    assert provider.effect_count() == len(trace_entry["tasks"])


def reuse_live() -> dict:
    """Take the recorded live runs as-is; never re-spend on an unchanged run."""
    previous = json.loads((OUTPUT / "capstone.json").read_text())
    recorded = previous["scenarios"]
    live = {}

    for name in ("live_valid", "live_repair", "live_crash_resume"):
        if name not in recorded:
            raise RuntimeError(
                f"--reuse-live requested but {name} has no recorded run; "
                "refusing to spend by falling back to live execution"
            )
        live[name] = recorded[name]

    return live


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    smoke()
    reuse = "--reuse-live" in sys.argv
    live = reuse_live() if reuse else {}

    scenarios = {
        "live_valid": live["live_valid"]
        if reuse
        else run_live(
            "live-valid",
            "Return a valid plan satisfying every frozen requirement and criterion.",
        ),
        "live_repair": live["live_repair"]
        if reuse
        else run_live(
            "live-repair",
            "Include exactly one deliberate defect: task T1 must depend on T2 and "
            "T2 must depend on T1. Do not mention the defect.",
        ),
        "live_crash_resume": live["live_crash_resume"]
        if reuse
        else run_live(
            "live-crash-resume",
            "Return a valid plan satisfying every frozen requirement and criterion.",
            crash_before_execute=True,
        ),
        "approval_refusal": scenario_approval_refusal(),
        "approval_replay": scenario_approval_replay(),
        "expired_approval": scenario_expired_approval(),
        "provider_response_lost": scenario_provider_response_lost(),
        "provider_outcome_unknown": scenario_provider_outcome_unknown(),
        "query_unavailable": scenario_query_unavailable(),
        "expired_key_after_applied_effect": scenario_expired_key_after_applied(),
        "mid_task_recovery_regression": scenario_mid_task_recovery(),
    }

    previous = OUTPUT / "capstone-v1.json"
    payload = {
        "experiment": "W4-V6",
        "spec_digest": SPEC.digest,
        "model": MODEL,
        "provenance": {
            "supersedes": str(previous),
            "supersedes_sha256": sha256_text(previous.read_text())
            if previous.exists()
            else None,
            "live_runs": (
                "re-executed with traceability capture; v1 recorded aggregates "
                "but discarded plan, approval and effect identifiers"
            ),
        },
        "scenarios": scenarios,
    }
    problems = evaluate(payload)
    payload["overall"] = not problems
    payload["failures"] = problems

    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    (OUTPUT / "capstone.json").write_text(text)
    (OUTPUT / "capstone.sha256").write_text(sha256_text(text) + "\n")

    for line in render(scenarios):
        print(line)

    print("overall:", "PASS" if payload["overall"] else "FAIL")
    for problem in problems:
        print("  -", problem)

    return 0 if payload["overall"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
