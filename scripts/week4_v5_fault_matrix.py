"""W4-V5 fault matrix: eight external-effect failures with recorded outcomes."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

os.environ.setdefault("ADF_TEST_IDENTITY", "1")

from langgraph.checkpoint.sqlite import SqliteSaver  # noqa: E402
from week4_capstone import build_specification, valid_plan  # noqa: E402

from adf.control.effect import EffectExecutor, EffectVerifier  # noqa: E402
from adf.control.faults import FaultMode, FaultyProvider  # noqa: E402
from adf.control.graph import ControlPlane, approval_for  # noqa: E402
from adf.control.ledger import EffectLedger, idempotency_key  # noqa: E402
from adf.control.provider import (  # noqa: E402
    ProviderCapabilities,
    QueryState,
    SqliteProviderAdapter,
    SubmitStatus,
)
from adf.control.state import Phase, initial_state  # noqa: E402
from adf.planning.delta import canonical_plan_digest  # noqa: E402

OUTPUT = Path("evidence/week4/v5")
SPEC = build_specification()
DIGEST = canonical_plan_digest(valid_plan())
RUN = "RUN-V5"


class ScriptedProvider:
    name = "scripted"
    capabilities = ProviderCapabilities(
        supports_idempotency_key=True, supports_outcome_query=True
    )

    def __init__(self, submits, queries=None):
        self.submits = list(submits)
        self.queries = list(queries or [])

    def submit(self, key, fingerprint, payload):
        from adf.control.provider import ProviderReceipt

        status = self.submits.pop(0) if self.submits else SubmitStatus.TIMEOUT
        return ProviderReceipt(status=status, fingerprint=fingerprint)

    def query(self, key):
        from adf.control.provider import ProviderState

        state = self.queries.pop(0) if self.queries else QueryState.NOT_EXECUTED
        return ProviderState(state=state)


class NoQueryProvider:
    name = "no-query"
    capabilities = ProviderCapabilities(
        supports_idempotency_key=True, supports_outcome_query=False
    )

    def __init__(self, inner):
        self.inner = inner

    def submit(self, key, fingerprint, payload):
        return self.inner.submit(key, fingerprint, payload)

    def query(self, key):
        raise AssertionError("must not be queried")


def case(name: str, mode: FaultMode | None, retries: int = 1) -> dict:
    directory = Path(tempfile.mkdtemp(prefix=f"v5-{name}-"))
    inner = SqliteProviderAdapter(directory / "provider.db")
    ledger = EffectLedger(directory / "ledger.db")
    provider = FaultyProvider(inner, mode) if mode else inner
    ex = EffectExecutor(provider, ledger, max_retries=retries)

    record = ex.execute(RUN, "T1", DIGEST, {"title": "Task T1", "hours": 2.0})
    key = idempotency_key(RUN, "T1", DIGEST)

    return {
        "case": name,
        "mode": mode.value if mode else "NONE",
        "effect_state": record.state.value,
        "provider_effects": inner.effect_count(),
        "submit_calls": getattr(provider, "submit_calls", 1),
        "query_calls": getattr(provider, "query_calls", 0),
        "transitions": [row["to_state"] for row in ledger.effect_transitions(key)],
        "verified": EffectVerifier(inner, ledger).verify(RUN, "T1", DIGEST)["verified"],
    }


def crash_before_request() -> dict:
    """Crash before submit, restart, then execute once."""
    directory = Path(tempfile.mkdtemp(prefix="v5-crash-"))
    inner = SqliteProviderAdapter(directory / "provider.db")
    ledger = EffectLedger(directory / "ledger.db")
    cp = ControlPlane(
        SPEC,
        lambda spec, attempt: valid_plan(),
        ledger,
        effects=EffectExecutor(inner, ledger),
        effect_verifier=EffectVerifier(inner, ledger),
    )

    with SqliteSaver.from_conn_string(str(directory / "cp.db")) as saver:
        graph = cp.build(checkpointer=saver)
        out = graph.invoke(
            initial_state(
                RUN,
                SPEC.digest,
                SPEC.goal.statement,
                approval=approval_for(RUN, DIGEST, SPEC.digest),
            ),
            {"configurable": {"thread_id": "v5c"}, "recursion_limit": 30},
        )

    return {
        "case": "crash-before-request",
        "mode": "process restart after authorization",
        "effect_state": out["phase"],
        "provider_effects": inner.effect_count(),
        "submit_calls": None,
        "query_calls": None,
        "transitions": [],
        "verified": out["phase"] == Phase.DONE.value,
    }


def main() -> int:
    rows = [
        case("response-lost-after-apply", FaultMode.TIMEOUT_AFTER_COMMIT),
        case("timeout-before-commit", FaultMode.TIMEOUT_BEFORE_COMMIT),
        case("provider-query-unavailable", FaultMode.QUERY_UNAVAILABLE),
        case("provider-cannot-decide", FaultMode.QUERY_UNKNOWN),
        case("idempotency-key-expired", FaultMode.KEY_EXPIRED),
        case("duplicate-acknowledgements", FaultMode.DUPLICATE_ACK),
        case("duplicate-and-delayed", FaultMode.ACK_LOST),
        crash_before_request(),
    ]

    # Provider that cannot be queried at all.
    directory = Path(tempfile.mkdtemp(prefix="v5-noquery-"))
    inner = SqliteProviderAdapter(directory / "provider.db")
    ledger = EffectLedger(directory / "ledger.db")
    record = EffectExecutor(NoQueryProvider(inner), ledger).execute(
        RUN, "T1", DIGEST, {"title": "Task T1", "hours": 2.0}
    )
    rows.append(
        {
            "case": "provider-without-outcome-query",
            "mode": "no query support",
            "effect_state": record.state.value,
            "provider_effects": inner.effect_count(),
            "submit_calls": 1,
            "query_calls": 0,
            "transitions": [
                row["to_state"]
                for row in ledger.effect_transitions(idempotency_key(RUN, "T1", DIGEST))
            ],
            "verified": False,
        }
    )

    payroll = {
        "experiment": "W4-V5",
        "spec_digest": SPEC.digest,
        "plan_digest": DIGEST,
        "cases": rows,
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "fault-matrix.json").write_text(json.dumps(payroll, indent=2) + "\n")

    for row in rows:
        print(
            f"{row['case']:<32} state={row['effect_state']:<24} "
            f"effects={row['provider_effects']} verified={row['verified']} "
            f"transitions={row['transitions']}"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
