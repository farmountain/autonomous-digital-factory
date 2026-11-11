"""W4-V4 evidence: transition trace, projection check and approval negatives."""

from __future__ import annotations

import json
import os
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

os.environ.setdefault("ADF_TEST_IDENTITY", "1")

from langgraph.checkpoint.sqlite import SqliteSaver  # noqa: E402
from week4_capstone import build_specification, valid_plan  # noqa: E402

from adf.control.authorization import authorize  # noqa: E402
from adf.control.graph import ControlPlane, approval_for  # noqa: E402
from adf.control.identity import (  # noqa: E402
    ApprovalPolicy,
    LocalTestAuthenticator,
)
from adf.control.ledger import EffectLedger  # noqa: E402
from adf.control.revocation import RevocationStore  # noqa: E402
from adf.control.state import Phase, initial_state  # noqa: E402
from adf.planning.delta import canonical_plan_digest  # noqa: E402

OUTPUT = Path("evidence/week4/v4")
SPEC = build_specification()
DIGEST = canonical_plan_digest(valid_plan())
RUN = "RUN-V4"
AUTH = LocalTestAuthenticator()
POLICY = ApprovalPolicy()
REVOCATION = RevocationStore()


def redact(evidence) -> dict:
    payload = evidence.model_dump(mode="json")
    payload["authentication_context"] = payload["authentication_context"][:24] + "..."
    return payload


def trace() -> dict:
    directory = Path(tempfile.mkdtemp(prefix="v4-"))
    ledger = EffectLedger(directory / "l.db")
    cp = ControlPlane(SPEC, lambda specification, attempt: valid_plan(), ledger)
    approval = approval_for(RUN, DIGEST, SPEC.digest)

    with SqliteSaver.from_conn_string(str(directory / "cp.db")) as saver:
        graph = cp.build(checkpointer=saver)
        out = graph.invoke(
            initial_state(RUN, SPEC.digest, SPEC.goal.statement, approval=approval),
            {"configurable": {"thread_id": "v4"}, "recursion_limit": 30},
        )

    transitions = ledger.transitions(RUN)
    projection = []
    for result in out["results"]:
        persisted = ledger.task_state(RUN, result["task_id"], DIGEST)
        projection.append(
            {
                "task_id": result["task_id"],
                "projected_status": result["status"],
                "persisted_state": persisted,
                "agree": result["status"] == persisted,
            }
        )

    ledger.close()

    return {
        "phase": out["phase"],
        "authorization": out["authorization"],
        "transitions": transitions,
        "projection": projection,
        "effects": [entry["task_id"] for entry in out["results"]],
        "verification": out.get("verification"),
    }


def negatives() -> list[dict]:
    base = approval_for(RUN, DIGEST, SPEC.digest, approval_id="APR-V4")
    cases = []

    def decide(name: str, record, **overrides) -> None:
        decision = authorize(
            phase=overrides.get("phase", Phase.VERIFIED.value),
            run_id=overrides.get("run_id", RUN),
            plan_digest=overrides.get("plan_digest", DIGEST),
            specification_digest=overrides.get("spec_digest", SPEC.digest),
            evidence=record.model_dump(mode="json") if record else None,
            authenticator=AUTH,
            policy=POLICY,
            revocation=REVOCATION,
            now=overrides.get("now"),
        )
        cases.append(
            {"case": name, "authorized": decision.authorized, "reason": decision.reason}
        )

    decide("valid approval", base)
    decide("no evidence", None)

    tampered = base.model_copy(update={"approver_subject": "finance-lead"})
    decide("tampered principal", tampered)

    resign = lambda **updates: (  # noqa: E731
        lambda changed: changed.model_copy(
            update={"authentication_context": AUTH.context_for(changed)}
        )
    )(base.model_copy(update=updates))

    decide("wrong run", resign(run_id="RUN-OTHER"))
    decide("wrong plan", resign(plan_digest="c" * 64))
    decide("wrong specification", resign(specification_digest="d" * 64))
    decide("wrong scope", resign(approval_scope="execute:single-task"))
    decide(
        "expired",
        resign(expires_at=(datetime.now(UTC) - timedelta(minutes=1)).isoformat()),
    )
    decide("denied decision", resign(decision="DENIED"))
    decide("rejected phase", base, phase=Phase.REJECTED.value)

    revoked = RevocationStore()
    revoked.revoke("APR-V4", "test")
    decision = authorize(
        phase=Phase.VERIFIED.value,
        run_id=RUN,
        plan_digest=DIGEST,
        specification_digest=SPEC.digest,
        evidence=base.model_dump(mode="json"),
        authenticator=AUTH,
        policy=POLICY,
        revocation=revoked,
    )
    cases.append(
        {
            "case": "revoked",
            "authorized": decision.authorized,
            "reason": decision.reason,
        }
    )

    unavailable = RevocationStore()
    unavailable.make_unavailable()
    decision = authorize(
        phase=Phase.VERIFIED.value,
        run_id=RUN,
        plan_digest=DIGEST,
        specification_digest=SPEC.digest,
        evidence=base.model_dump(mode="json"),
        authenticator=AUTH,
        policy=POLICY,
        revocation=unavailable,
    )
    cases.append(
        {
            "case": "revocation unavailable",
            "authorized": decision.authorized,
            "reason": decision.reason,
        }
    )

    return cases


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)

    trace_payload = trace()
    (OUTPUT / "transition-trace.json").write_text(
        json.dumps(trace_payload, indent=2) + "\n"
    )

    base = approval_for(RUN, DIGEST, SPEC.digest, approval_id="APR-V4")
    approval_payload = {
        "approval_example_redacted": redact(base),
        "negative_cases": negatives(),
        "identity_mode": "local-test-fixture (NOT production authentication)",
    }
    (OUTPUT / "approval-and-negative-cases.json").write_text(
        json.dumps(approval_payload, indent=2) + "\n"
    )

    print("phase:", trace_payload["phase"])
    print(
        "projection agrees:", all(row["agree"] for row in trace_payload["projection"])
    )
    print("transitions:", len(trace_payload["transitions"]))
    for row in approval_payload["negative_cases"]:
        print(f"{row['case']:<24} authorized={row['authorized']} {row['reason'][:60]}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
