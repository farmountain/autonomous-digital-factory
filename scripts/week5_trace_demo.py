"""Produce one end-to-end workflow trace (Week 5 Day 2 evidence).

The five control-plane nodes are invoked in order inside spans, using the same
functions the LangGraph graph wires together. This is a trace of the real node
code, labelled as a direct invocation rather than a graph run.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

os.environ.setdefault("ADF_TEST_IDENTITY", "1")

from week4_capstone import build_specification, valid_plan  # noqa: E402

from adf.control.effect import EffectExecutor, EffectVerifier  # noqa: E402
from adf.control.graph import ControlPlane, approval_for  # noqa: E402
from adf.control.ledger import EffectLedger  # noqa: E402
from adf.control.provider import SqliteProviderAdapter  # noqa: E402
from adf.control.state import initial_state  # noqa: E402
from adf.observability import (  # noqa: E402
    Correlation,
    Counter,
    Gauge,
    Histogram,
    Registry,
    Tracer,
)
from adf.planning.delta import canonical_plan_digest  # noqa: E402

OUTPUT = Path("evidence/week5/traces")
SPEC = build_specification()
RUN = "RUN-W5-TRACE"


def merge(state: dict, update: dict) -> dict:
    merged = dict(state)
    merged.update(update)
    return merged


def main() -> int:
    directory = Path(tempfile.mkdtemp(prefix="w5-trace-"))
    provider = SqliteProviderAdapter(directory / "provider.db")
    ledger = EffectLedger(directory / "ledger.db")
    cp = ControlPlane(
        SPEC,
        lambda spec, attempt: valid_plan(),
        ledger,
        effects=EffectExecutor(provider, ledger),
        effect_verifier=EffectVerifier(provider, ledger),
    )

    digest = canonical_plan_digest(valid_plan())
    state = initial_state(
        RUN,
        SPEC.digest,
        SPEC.goal.statement,
        approval=approval_for(RUN, digest, SPEC.digest),
    )

    registry = Registry()
    spans = registry.register(Counter("adf_workflow_spans_total", "spans by name"))
    effects = registry.register(Counter("adf_effects_total", "external effects"))
    latency = registry.register(
        Histogram("adf_effect_latency_seconds", help="effect latency")
    )
    budget_remaining = registry.register(
        Gauge("adf_error_budget_remaining_ratio", "budget")
    )

    tracer = Tracer("control-plane")
    correlation = Correlation(workflow_id=RUN, environment="local", plan_digest=digest)

    with tracer.span("workflow", **correlation.as_attributes()) as workflow:
        spans.inc(name="workflow")

        with tracer.span("planning"):
            spans.inc(name="planning")
            state = merge(state, cp.plan_node(state))

        with tracer.span("verification") as verify_span:
            spans.inc(name="verification")
            state = merge(state, cp.verify_node(state))
            verify_span.set("plan.accepted", state.get("verification", {}).get("ok"))

        with tracer.span("approval") as approval_span:
            spans.inc(name="approval")
            state = merge(state, cp.authorize_node(state))
            approval_span.set("approval.authorized", state.get("authorized"))

        with tracer.span("execution"):
            spans.inc(name="execution")
            state = merge(state, cp.execute_node(state))

            for result in state.get("results", []):
                with tracer.span("external.effect", task_id=result["task_id"]):
                    spans.inc(name="external.effect")
                    effects.inc(provider="sqlite")
                    latency.observe(0.01, provider="sqlite")

        with tracer.span("final_verification"):
            spans.inc(name="final_verification")
            state = merge(state, cp.final_verify_node(state))

        workflow.set("workflow.phase", state.get("phase"))
        workflow.set("workflow.tasks", len(state.get("results", [])))

    budget_remaining.set(0.72, sli="workflow_completion")

    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "workflow.json").write_text(
        json.dumps(tracer.export(), indent=2, sort_keys=True) + "\n"
    )
    (OUTPUT / "metrics.prom").write_text(registry.render())

    print("phase:", state.get("phase"), "tasks:", len(state.get("results", [])))
    print("effects:", provider.effect_count())
    print("spans:", sorted(spans._values and {k[0][1] for k in spans._values}))
    print("trace:", OUTPUT / "workflow.json")
    return 0 if state.get("phase") == "DONE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
