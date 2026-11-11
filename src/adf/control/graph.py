"""The ADF control plane as a LangGraph StateGraph (Week 4 W4.3).

    plan -> verify --(invalid, budget left)--> plan
                  --(invalid, exhausted)-----> END (REJECTED)
                  --(valid)-----------------> authorize
    authorize --(authorized)--> execute -> final_verify -> END (DONE)
              --(refused)---> END (REFUSED)

Checkpoints are written by the caller's checkpointer, and the graph can be
compiled with `interrupt_before=["execute"]` so a human (or a crash) sits
between AUTHORIZED and EXECUTED.

The executor refuses to act unless state["authorized"] is true; it does not
infer permission from a verified plan.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from langgraph.graph import END, StateGraph

from adf.control.authorization import authorize
from adf.control.crash import CrashPlan
from adf.control.effect import EffectExecutor, EffectState, EffectVerifier
from adf.control.identity import (
    ApprovalEvidence,
    ApprovalPolicy,
    LocalTestAuthenticator,
)
from adf.control.ledger import EffectLedger, idempotency_key
from adf.control.planner import PLANNER_CONTRACT_VERSION as PLANNER_CONTRACT_VERSION
from adf.control.planner import PlannerProtocol, as_planner
from adf.control.revocation import RevocationStore
from adf.control.state import (
    Attempt,
    Phase,
    RunState,
    TaskResult,
    Transition,
)
from adf.control.task_state import TaskExecution, TaskState
from adf.planning.delta import canonical_plan_digest
from adf.planning.graph import topological_sort, validate_dag
from adf.planning.plan import Plan
from adf.planning.specification import FrozenSpecification
from adf.verifier.adapters import InProcessVerifier

Planner = Callable[[FrozenSpecification, int], Plan] | PlannerProtocol


def _transition(state: RunState, node: str, phase: Phase, detail: str = "") -> dict:
    return Transition(
        run_id=state.get("run_id", "unknown"),
        seq=len(state.get("transitions", [])) + 1,
        node=node,
        phase=phase.value,
        detail=detail,
    ).model_dump()


def _identity(item: dict) -> tuple:
    return (
        item.get("code"),
        item.get("requirement_id"),
        item.get("criterion_id"),
        item.get("task_id"),
    )


class ControlPlane:
    def __init__(
        self,
        specification: FrozenSpecification,
        planner: Planner,
        ledger: EffectLedger,
        max_retries: int = 2,
        verifier=None,
        crash_plan: CrashPlan | None = None,
        steps_by_task: dict[str, int] | None = None,
        effects: EffectExecutor | None = None,
        effect_verifier: EffectVerifier | None = None,
        authenticator: LocalTestAuthenticator | None = None,
        approval_policy: ApprovalPolicy | None = None,
        revocation: RevocationStore | None = None,
    ) -> None:
        self.specification = specification
        self.planner = as_planner(planner)
        self.ledger = ledger
        self.max_retries = max_retries
        # Verification is independent of planning: a separate implementation,
        # and optionally a separate process.
        self.verifier = verifier or InProcessVerifier()
        self.crash_plan = crash_plan
        self.steps_by_task = steps_by_task or {}
        # Fail closed unless an identity stack is configured. The local test
        # fixture is only enabled when the environment says so explicitly.
        self.identity_mode = "external"

        if authenticator is None and os.environ.get("ADF_TEST_IDENTITY") == "1":
            authenticator, approval_policy, revocation = local_test_authorities()
            self.identity_mode = "local-test-fixture"

        self.authenticator = authenticator
        self.approval_policy = approval_policy
        self.revocation = revocation
        self.effects = effects
        self.effect_verifier = effect_verifier

    # -- nodes ---------------------------------------------------------------

    def plan_node(self, state: RunState) -> dict:
        attempt = state.get("retries", 0) + 1
        max_attempts = state.get("max_retries", self.max_retries)
        outcome = self.planner.plan(
            self.specification, attempt, state.get("previous_issues") or []
        )

        plan = outcome.plan
        record = Attempt(
            attempt=attempt,
            plan_digest=canonical_plan_digest(plan) if plan else None,
            error_code=outcome.error_code,
            provider=outcome.provider,
            model=outcome.model,
            prompt_digest=outcome.prompt_digest,
            cost_usd=outcome.cost_usd,
            latency_s=outcome.latency_s,
            raw_response=outcome.raw or None,
        )

        if plan is None:
            exhausted = attempt >= max_attempts
            phase = Phase.FAILED if exhausted else Phase.PLANNING

            return {
                "plan": None,
                "plan_digest": None,
                "attempts": [*state.get("attempts", []), record.model_dump()],
                "retries": attempt,
                "phase": phase.value,
                "error": f"{outcome.error_code}: {outcome.error_message}",
                "transitions": [
                    _transition(
                        state,
                        "plan",
                        phase,
                        f"attempt {attempt} failed: {outcome.error_code}",
                    )
                ],
            }

        return {
            "plan": plan.model_dump(mode="json"),
            "plan_digest": record.plan_digest,
            "attempts": [*state.get("attempts", []), record.model_dump()],
            "retries": attempt,
            "phase": Phase.VERIFYING.value,
            "transitions": [
                _transition(state, "plan", Phase.VERIFYING, f"attempt {attempt}")
            ],
        }

    def verify_node(self, state: RunState) -> dict:
        result = self.verifier.verify(
            specification=self.specification.model_dump(mode="json"),
            plan=state["plan"],
            plan_digest=state.get("plan_digest"),
            spec_digest=self.specification.digest,
        )
        issues = [item.model_dump() for item in result.issues]

        previous = state.get("previous_issues") or []
        previous_keys = {_identity(item) for item in previous}
        introduced = [item for item in issues if _identity(item) not in previous_keys]
        introduced_codes = [item["code"] for item in introduced] if previous else []

        accepted = not issues and not introduced_codes
        phase = (
            Phase.VERIFIED
            if accepted
            else (
                Phase.PLANNING
                if state.get("retries", 0) < state.get("max_retries", self.max_retries)
                else Phase.REJECTED
            )
        )

        attempts = list(state.get("attempts", []))
        if attempts:
            attempts[-1] = {
                **attempts[-1],
                "issue_codes": [item["code"] for item in issues],
                "scope_codes": [
                    item["code"]
                    for item in issues
                    if item["code"]
                    in {"SCOPE_REDUCTION", "GOAL_CHANGED", "CONSTRAINT_LOOSENED"}
                ],
                "introduced_codes": introduced_codes,
                "accepted": accepted,
            }

        return {
            "issues": issues,
            "introduced": introduced_codes,
            "attempts": attempts,
            "verification": {
                "ok": result.ok,
                "issues": issues,
                "checks_run": list(result.checks_run),
                "verifier_version": result.verifier_version,
            },
            "previous_issues": issues,
            "phase": phase.value,
            "transitions": [
                _transition(
                    state,
                    "verify",
                    phase,
                    "clean" if accepted else f"{len(issues)} issue(s)",
                )
            ],
        }

    def authorize_node(self, state: RunState) -> dict:
        decision = authorize(
            phase=state.get("phase", ""),
            run_id=state["run_id"],
            plan_digest=state.get("plan_digest"),
            specification_digest=self.specification.digest,
            evidence=state.get("approval"),
            authenticator=self.authenticator,
            policy=self.approval_policy,
            revocation=self.revocation,
        )
        phase = Phase.AUTHORIZED if decision.authorized else Phase.REFUSED

        return {
            "authorized": decision.authorized,
            "authorization": decision.model_dump(),
            "phase": phase.value,
            "transitions": [_transition(state, "authorize", phase, decision.reason)],
        }

    def execute_node(self, state: RunState) -> dict:
        if not state.get("authorized") or not state.get("authorization", {}).get(
            "token"
        ):
            return {
                "results": [],
                "phase": Phase.REFUSED.value,
                "error": "Execution refused: run is not authorized.",
                "transitions": [
                    _transition(
                        state, "execute", Phase.REFUSED, "no authorization token"
                    )
                ],
            }

        if self.effects is not None:
            return self._execute_external(state)

        plan = Plan(**state["plan"])
        plan_digest = state["plan_digest"]
        run_id = state["run_id"]
        attempt_id = f"{run_id}:attempt-{state.get('retries', 0)}"
        results = []
        recovery: list[dict] = []

        graph = validate_dag({task.id: list(task.dependencies) for task in plan.tasks})
        tasks_by_id = {task.id: task for task in plan.tasks}

        for task_id in topological_sort(graph):
            task = tasks_by_id[task_id]
            key = idempotency_key(run_id, task_id, plan_digest)
            steps_total = self.steps_by_task.get(task_id, 1)
            self._crash("before_task", task_id)

            persisted = self.ledger.task_state(run_id, task_id, plan_digest)
            execution = TaskExecution(
                task_id=task_id,
                state=TaskState(persisted) if persisted else TaskState.PLANNED,
                steps_applied=self.ledger.sink_step_count(key),
                steps_total=steps_total,
            )

            def move(
                target: TaskState,
                reason: str,
                task_id: str = task_id,
                key: str = key,
                steps_total: int = steps_total,
            ) -> None:
                nonlocal execution
                previous = execution.state
                execution = execution.move(target)
                self.ledger.record_transition(
                    run_id,
                    task_id,
                    plan_digest,
                    previous.value,
                    execution.state.value,
                    steps_applied=self.ledger.sink_step_count(key),
                    reason=reason,
                    attempt_id=attempt_id,
                    idempotency_key=key,
                    evidence_ref=f"sink:{self.ledger.sink_step_count(key)}/{steps_total}",
                )

            if execution.state is TaskState.VERIFIED:
                results.append(
                    TaskResult(
                        task_id=task_id,
                        idempotency_key=key,
                        status=execution.state.value,
                        detail="already verified",
                        created=False,
                    ).model_dump()
                )
                continue

            applied = self.ledger.sink_step_count(key)

            if applied >= steps_total:
                self._crash("during_recovery", task_id)

                if execution.state is TaskState.PLANNED:
                    # Sink evidence exists for a task this process never started:
                    # treat it as started, never as succeeded.
                    move(TaskState.STARTED, "sink evidence precedes local start")

                if execution.state is TaskState.STARTED:
                    move(TaskState.OUTCOME_UNKNOWN, "restart with unconfirmed sink")

                if execution.state is TaskState.OUTCOME_UNKNOWN:
                    move(TaskState.RECONCILIATION_REQUIRED, "sink evidence is complete")

                if execution.state is not TaskState.EFFECT_CONFIRMED:
                    self.ledger.confirm(
                        key,
                        run_id,
                        task_id,
                        plan_digest,
                        {"title": task.title, "hours": task.estimated_hours},
                    )
                    move(TaskState.EFFECT_CONFIRMED, "reconciled from sink")

                recovery.append(
                    {"task_id": task_id, "action": "reconciled", "steps": applied}
                )
                results.append(
                    TaskResult(
                        task_id=task_id,
                        idempotency_key=key,
                        status=execution.state.value,
                        detail=(
                            f"effect already applied ({applied} step(s)); reconciled"
                        ),
                        created=False,
                    ).model_dump()
                )
                continue

            if execution.state is TaskState.PLANNED:
                move(TaskState.STARTED, "execution begins")

            for step in range(applied + 1, steps_total + 1):
                if step > 1:
                    self._crash("during_multi_step", task_id)

                self._crash("before_effect", task_id)
                self.ledger.apply_step(key, step)
                self._crash("after_effect_before_ledger", task_id)

            self.ledger.confirm(
                key,
                run_id,
                task_id,
                plan_digest,
                {"title": task.title, "hours": task.estimated_hours},
            )
            move(TaskState.EFFECT_CONFIRMED, f"{steps_total} step(s) applied")

            results.append(
                TaskResult(
                    task_id=task_id,
                    idempotency_key=key,
                    status=execution.state.value,
                    detail=f"{steps_total} step(s) applied",
                    created=True,
                ).model_dump()
            )
            self._crash("after_ledger_before_checkpoint", task_id)
            self._crash("between_tasks", task_id)

        return {
            "results": results,
            "recovery": recovery,
            "phase": Phase.EXECUTING.value,
            "transitions": [
                _transition(
                    state, "execute", Phase.EXECUTING, f"{len(results)} task(s)"
                )
            ],
        }

    def _execute_external(self, state: RunState) -> dict:
        plan = Plan(**state["plan"])
        plan_digest = state["plan_digest"]
        run_id = state["run_id"]
        results = []
        blocked: str | None = None

        graph = validate_dag({task.id: list(task.dependencies) for task in plan.tasks})
        tasks_by_id = {task.id: task for task in plan.tasks}

        for task_id in topological_sort(graph):
            task = tasks_by_id[task_id]
            key = idempotency_key(run_id, task_id, plan_digest)
            persisted = self.ledger.task_state(run_id, task_id, plan_digest)
            execution = TaskExecution(
                task_id=task_id,
                state=TaskState(persisted) if persisted else TaskState.PLANNED,
            )

            def move(
                target: TaskState, reason: str, task_id=task_id, key=key
            ) -> TaskExecution:
                nonlocal execution
                previous = execution.state
                execution = execution.move(target)
                self.ledger.record_transition(
                    run_id,
                    task_id,
                    plan_digest,
                    previous.value,
                    execution.state.value,
                    steps_applied=self.ledger.sink_step_count(key),
                    reason=reason,
                    idempotency_key=key,
                    evidence_ref=f"effect:{key[:12]}",
                )
                return execution

            if execution.state is TaskState.VERIFIED:
                results.append(
                    TaskResult(
                        task_id=task_id,
                        idempotency_key=key,
                        status=execution.state.value,
                        detail="already verified",
                        created=False,
                    ).model_dump()
                )
                continue

            if execution.state is TaskState.PLANNED:
                move(TaskState.STARTED, "external execution begins")

            record = self.effects.execute(
                run_id,
                task_id,
                plan_digest,
                {"title": task.title, "hours": task.estimated_hours},
            )

            if record.state in {
                EffectState.PROVIDER_ACKNOWLEDGED,
                EffectState.RECONCILED,
                EffectState.VERIFIED,
            }:
                move(TaskState.EFFECT_CONFIRMED, f"provider: {record.state.value}")
                results.append(
                    TaskResult(
                        task_id=task_id,
                        idempotency_key=key,
                        status=execution.state.value,
                        detail=record.detail,
                        created=True,
                    ).model_dump()
                )
                continue

            if record.state in {
                EffectState.OUTCOME_UNKNOWN,
                EffectState.RECONCILIATION_REQUIRED,
            }:
                move(TaskState.OUTCOME_UNKNOWN, "provider outcome unknown")
                blocked = f"{task_id}: {record.state.value}"
                results.append(
                    TaskResult(
                        task_id=task_id,
                        idempotency_key=key,
                        status=execution.state.value,
                        detail=record.detail,
                        created=False,
                    ).model_dump()
                )
                break

            move(TaskState.FAILED, record.detail or "provider rejected")
            blocked = f"{task_id}: FAILED"
            results.append(
                TaskResult(
                    task_id=task_id,
                    idempotency_key=key,
                    status=execution.state.value,
                    detail=record.detail,
                    created=False,
                ).model_dump()
            )
            break

        phase = Phase.OUTCOME_UNKNOWN if blocked else Phase.EXECUTING

        return {
            "results": results,
            "phase": phase.value,
            "error": f"Blocked: {blocked}" if blocked else None,
            "transitions": [
                _transition(state, "execute", phase, f"{len(results)} task(s)")
            ],
        }

    def _crash(self, point: str, task_id: str | None = None) -> None:
        if self.crash_plan is not None:
            self.crash_plan.hit(point, task_id)

    def _after_execute(self, state: RunState) -> str:
        return (
            END if state.get("phase") == Phase.OUTCOME_UNKNOWN.value else "final_verify"
        )

    def final_verify_node(self, state: RunState) -> dict:
        self._crash("before_final_verify")

        if self.effect_verifier is not None:
            return self._final_verify_external(state)

        plan = Plan(**state["plan"])
        run_id = state["run_id"]
        plan_digest = state["plan_digest"]
        failures = []
        verified = 0
        order = topological_sort(
            validate_dag({task.id: list(task.dependencies) for task in plan.tasks})
        )
        tasks_by_id = {task.id: task for task in plan.tasks}

        for task in (tasks_by_id[task_id] for task_id in order):
            key = idempotency_key(run_id, task.id, plan_digest)
            persisted = self.ledger.task_state(run_id, task.id, plan_digest)

            if persisted is None:
                failures.append(f"{task.id}: no execution state")
                continue

            execution = TaskExecution(task_id=task.id, state=TaskState(persisted))

            if execution.state is TaskState.EFFECT_CONFIRMED:
                execution = execution.move(TaskState.VERIFIED)
                self.ledger.save_task_state(
                    run_id,
                    task.id,
                    plan_digest,
                    execution.state.value,
                    self.ledger.sink_step_count(key),
                )
                self.ledger.append_transition(
                    run_id,
                    task.id,
                    plan_digest,
                    TaskState.EFFECT_CONFIRMED.value,
                    TaskState.VERIFIED.value,
                    reason="final verification",
                    idempotency_key=key,
                )

            if execution.state is TaskState.VERIFIED:
                verified += 1
            else:
                failures.append(f"{task.id}: state {execution.state.value}")

        ok = verified == len(plan.tasks) and not failures
        phase = Phase.DONE if ok else Phase.FAILED

        results = []
        for task in (tasks_by_id[task_id] for task_id in order):
            key = idempotency_key(run_id, task.id, plan_digest)
            state_value = self.ledger.task_state(run_id, task.id, plan_digest)
            results.append(
                TaskResult(
                    task_id=task.id,
                    idempotency_key=key,
                    status=state_value or "MISSING",
                    detail="projected from persisted execution state",
                    created=False,
                ).model_dump()
            )

        return {
            "results": results,
            "phase": phase.value,
            "error": None if ok else f"Unverified tasks: {failures}",
            "transitions": [
                _transition(
                    state,
                    "final_verify",
                    phase,
                    f"{verified}/{len(plan.tasks)} verified",
                )
            ],
        }

    def _final_verify_external(self, state: RunState) -> dict:
        plan = Plan(**state["plan"])
        plan_digest = state["plan_digest"]
        run_id = state["run_id"]
        order = topological_sort(
            validate_dag({task.id: list(task.dependencies) for task in plan.tasks})
        )
        failures = []
        results = []

        for task_id in order:
            key = idempotency_key(run_id, task_id, plan_digest)
            verdict = self.effect_verifier.verify(run_id, task_id, plan_digest)
            persisted = self.ledger.task_state(run_id, task_id, plan_digest)

            if not verdict["verified"]:
                failures.append(f"{task_id}: {verdict['reason']}")
                results.append(
                    TaskResult(
                        task_id=task_id,
                        idempotency_key=key,
                        status=persisted or "MISSING",
                        detail=verdict["reason"],
                        created=False,
                    ).model_dump()
                )
                continue

            if self.effects is not None:
                self.effects.mark_verified(run_id, task_id, plan_digest)

            if persisted == TaskState.EFFECT_CONFIRMED.value:
                self.ledger.record_transition(
                    run_id,
                    task_id,
                    plan_digest,
                    TaskState.EFFECT_CONFIRMED.value,
                    TaskState.VERIFIED.value,
                    steps_applied=self.ledger.sink_step_count(key),
                    reason="independent provider verification",
                    idempotency_key=key,
                    evidence_ref=f"provider:{key[:12]}",
                )

            results.append(
                TaskResult(
                    task_id=task_id,
                    idempotency_key=key,
                    status=TaskState.VERIFIED.value,
                    detail="verified against provider state",
                    created=False,
                ).model_dump()
            )

        ok = not failures
        phase = Phase.DONE if ok else Phase.OUTCOME_UNKNOWN

        return {
            "results": results,
            "phase": phase.value,
            "error": None if ok else f"Unverified effects: {failures}",
            "transitions": [
                _transition(
                    state,
                    "final_verify",
                    phase,
                    f"{len(results) - len(failures)}/{len(results)} verified",
                )
            ],
        }

    # -- graph ---------------------------------------------------------------

    def _after_plan(self, state: RunState) -> str:
        if state.get("phase") == Phase.VERIFYING.value:
            return "verify"
        if state.get("phase") == Phase.PLANNING.value:
            return "plan"
        return END

    def _after_verify(self, state: RunState) -> str:
        if state.get("phase") == Phase.VERIFIED.value:
            return "authorize"
        if state.get("phase") == Phase.PLANNING.value:
            return "plan"
        return END

    def _after_authorize(self, state: RunState) -> str:
        return "execute" if state.get("authorized") else END

    def build(
        self,
        checkpointer: Any | None = None,
        interrupt_before_execute: bool = False,
        interrupt_before_authorize: bool = False,
    ) -> Any:
        graph = StateGraph(RunState)

        graph.add_node("plan", self.plan_node)
        graph.add_node("verify", self.verify_node)
        graph.add_node("authorize", self.authorize_node)
        graph.add_node("execute", self.execute_node)
        graph.add_node("final_verify", self.final_verify_node)

        graph.set_entry_point("plan")
        graph.add_conditional_edges(
            "plan", self._after_plan, {"plan": "plan", "verify": "verify", END: END}
        )
        graph.add_conditional_edges(
            "verify",
            self._after_verify,
            {"plan": "plan", "authorize": "authorize", END: END},
        )
        graph.add_conditional_edges(
            "authorize", self._after_authorize, {"execute": "execute", END: END}
        )
        graph.add_conditional_edges(
            "execute", self._after_execute, {"final_verify": "final_verify", END: END}
        )
        graph.add_edge("final_verify", END)

        stops = []

        if interrupt_before_authorize:
            stops.append("authorize")
        elif interrupt_before_execute:
            stops.append("execute")

        return graph.compile(
            checkpointer=checkpointer,
            interrupt_before=stops or None,
        )


def approval_for(
    run_id: str,
    plan_digest: str,
    specification_digest: str,
    authenticator: LocalTestAuthenticator | None = None,
    approver: str = "ops-lead",
    scope: str = "execute:plan",
    policy_version: str = "policy-2026-11",
    minutes: int = 60,
    approval_id: str | None = None,
) -> ApprovalEvidence:
    """Build a signed test approval. Local fixture, not production identity."""
    auth = authenticator or LocalTestAuthenticator()
    now = datetime.now(UTC)
    evidence = ApprovalEvidence(
        approval_id=approval_id or f"APR-{run_id}",
        run_id=run_id,
        plan_digest=plan_digest,
        specification_digest=specification_digest,
        approver_subject=approver,
        authentication_context="",
        approval_scope=scope,
        policy_version=policy_version,
        issued_at=now.isoformat(),
        expires_at=datetime.fromtimestamp(
            now.timestamp() + minutes * 60, tz=UTC
        ).isoformat(),
        decision="APPROVED",
        issuer=auth.issuer,
    )

    return evidence.model_copy(
        update={"authentication_context": auth.context_for(evidence)}
    )


def local_test_authorities():
    """Fixture bundle for tests: authenticator, policy, revocation store."""
    authenticator = LocalTestAuthenticator()
    return authenticator, ApprovalPolicy(), RevocationStore()
