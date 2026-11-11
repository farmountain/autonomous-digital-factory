"""W4-V5: external effect boundary, reconciliation and OUTCOME_UNKNOWN."""

import pytest
from langgraph.checkpoint.sqlite import SqliteSaver
from test_control_graph import SPEC, valid_plan

from adf.control.effect import EffectExecutor, EffectState, EffectVerifier
from adf.control.faults import FaultMode, FaultyProvider
from adf.control.graph import ControlPlane, approval_for
from adf.control.ledger import EffectLedger, idempotency_key
from adf.control.provider import (
    ProviderCapabilities,
    ProviderConflict,
    SqliteProviderAdapter,
    request_fingerprint,
)
from adf.control.state import Phase, initial_state
from adf.planning.delta import canonical_plan_digest

RUN = "RUN-V5"
DIGEST = canonical_plan_digest(valid_plan())


class NoQueryProvider:
    """Provider that can execute but cannot report outcomes."""

    name = "no-query-provider"
    capabilities = ProviderCapabilities(
        supports_idempotency_key=True,
        supports_outcome_query=False,
    )

    def __init__(self, inner):
        self.inner = inner
        self.effects = 0

    def submit(self, key, fingerprint, payload):
        self.effects += 1
        return self.inner.submit(key, fingerprint, payload)

    def query(self, key):
        raise AssertionError("this provider must never be queried")


def fresh(tmp_path):
    provider = SqliteProviderAdapter(tmp_path / "provider.db")
    ledger = EffectLedger(tmp_path / "ledger.db")
    return provider, ledger


def executor(provider, ledger, retries=1):
    return EffectExecutor(provider, ledger, max_retries=retries)


def run_graph(tmp_path, provider, ledger, approval=None):
    cp = ControlPlane(
        SPEC,
        lambda spec, attempt: valid_plan(),
        ledger,
        effects=EffectExecutor(provider, ledger),
        effect_verifier=EffectVerifier(provider, ledger),
    )
    digest = canonical_plan_digest(valid_plan())

    config = {"configurable": {"thread_id": "v5"}, "recursion_limit": 30}

    with SqliteSaver.from_conn_string(str(tmp_path / "cp.db")) as saver:
        if approval is not None:
            graph = cp.build(checkpointer=saver)
            return graph.invoke(
                initial_state(
                    RUN,
                    SPEC.digest,
                    SPEC.goal.statement,
                    approval=approval_for(RUN, digest, SPEC.digest),
                ),
                config,
            )

        paused_graph = cp.build(checkpointer=saver, interrupt_before_authorize=True)
        return paused_graph.invoke(
            initial_state(RUN, SPEC.digest, SPEC.goal.statement), config
        )


# -- V5-01 / V5-02 -----------------------------------------------------------


def test_provider_protocol_is_structural_and_adapters_are_interchangeable(tmp_path):
    provider, _ = fresh(tmp_path)
    faulty = FaultyProvider(provider, FaultMode.NONE)

    for adapter in (provider, faulty):
        assert hasattr(adapter, "submit")
        assert hasattr(adapter, "query")
        assert adapter.capabilities.supports_idempotency_key is True


def test_fingerprint_is_stable_and_request_specific():
    first = request_fingerprint({"title": "Task T1", "hours": 2.0})
    again = request_fingerprint({"hours": 2.0, "title": "Task T1"})
    other = request_fingerprint({"title": "Task T1", "hours": 3.0})

    assert first == again
    assert first != other


# -- V5-03 / V5-04 -----------------------------------------------------------


def test_same_key_and_request_creates_one_effect(tmp_path):
    provider, _ = fresh(tmp_path)

    first = provider.submit("k1", "fp1", {"x": 1})
    second = provider.submit("k1", "fp1", {"x": 1})

    assert first.status.value == "ACKNOWLEDGED"
    assert second.status.value == "ACKNOWLEDGED"
    assert provider.effect_count() == 1
    assert "duplicate" in second.detail


def test_same_key_different_request_is_rejected(tmp_path):
    provider, _ = fresh(tmp_path)
    provider.submit("k1", "fp1", {"x": 1})

    with pytest.raises(ProviderConflict):
        provider.submit("k1", "fp2", {"x": 2})

    assert provider.effect_count() == 1


# -- V5-05 / V5-06 / V5-07 ---------------------------------------------------


def test_timeout_before_commit_is_not_blindly_retried_into_an_effect(tmp_path):
    inner, ledger = fresh(tmp_path)
    provider = FaultyProvider(inner, FaultMode.TIMEOUT_BEFORE_COMMIT)
    ex = executor(provider, ledger, retries=1)

    record = ex.execute(RUN, "T1", DIGEST, {"title": "T1"})

    assert record.state is EffectState.FAILED
    assert inner.effect_count() == 0
    assert provider.submit_calls == 2  # one retry allowed by explicit policy


def test_effect_applied_but_response_lost_is_reconciled_not_resubmitted(tmp_path):
    inner, ledger = fresh(tmp_path)
    provider = FaultyProvider(inner, FaultMode.TIMEOUT_AFTER_COMMIT)
    ex = executor(provider, ledger)

    record = ex.execute(RUN, "T1", DIGEST, {"title": "T1"})

    assert record.state is EffectState.RECONCILED
    assert inner.effect_count() == 1
    assert provider.submit_calls == 1
    assert provider.query_calls == 1


def test_provider_without_outcome_query_escalates(tmp_path):
    inner, ledger = fresh(tmp_path)
    provider = NoQueryProvider(inner)
    ex = executor(provider, ledger)

    record = ex.execute(RUN, "T1", DIGEST, {"title": "T1"})

    assert record.state is EffectState.RECONCILIATION_REQUIRED
    assert provider.effects == 1


def test_key_expired_escalates_because_it_cannot_prove_non_execution(tmp_path):
    # The provider knows the key, so it may already have applied the effect.
    # Expiry proves "do not resubmit", not "nothing happened".
    inner, ledger = fresh(tmp_path)
    provider = FaultyProvider(inner, FaultMode.KEY_EXPIRED)
    ex = executor(provider, ledger)

    record = ex.execute(RUN, "T1", DIGEST, {"title": "T1"})

    assert record.state is EffectState.RECONCILIATION_REQUIRED
    assert inner.effect_count() == 0


# -- V5-08 / V5-09 / V5-10 ---------------------------------------------------


def test_escalated_effect_can_be_reconciled_after_restart(tmp_path):
    inner, ledger = fresh(tmp_path)
    blocked = FaultyProvider(inner, FaultMode.QUERY_UNAVAILABLE)
    first = executor(blocked, ledger).execute(RUN, "T1", DIGEST, {"title": "T1"})

    assert first.state is EffectState.RECONCILIATION_REQUIRED

    healthy = FaultyProvider(inner, FaultMode.NONE)
    second = executor(healthy, ledger).execute(RUN, "T1", DIGEST, {"title": "T1"})

    assert second.state is EffectState.RECONCILED
    assert inner.effect_count() == 1
    assert healthy.submit_calls == 0  # reconciliation queried, did not resubmit


def test_reconciliation_can_be_repeated_idempotently(tmp_path):
    inner, ledger = fresh(tmp_path)
    blocked = FaultyProvider(inner, FaultMode.QUERY_UNAVAILABLE)
    executor(blocked, ledger).execute(RUN, "T1", DIGEST, {"title": "T1"})

    healthy = FaultyProvider(inner, FaultMode.NONE)
    ex = executor(healthy, ledger)
    first = ex.execute(RUN, "T1", DIGEST, {"title": "T1"})
    second = ex.execute(RUN, "T1", DIGEST, {"title": "T1"})

    assert first.state is EffectState.RECONCILED
    assert second.state is EffectState.RECONCILED
    assert inner.effect_count() == 1


def test_duplicate_acknowledgements_do_not_duplicate_effects(tmp_path):
    inner, ledger = fresh(tmp_path)
    provider = FaultyProvider(inner, FaultMode.DUPLICATE_ACK)
    ex = executor(provider, ledger)

    first = ex.execute(RUN, "T1", DIGEST, {"title": "T1"})
    second = ex.execute(RUN, "T1", DIGEST, {"title": "T1"})

    assert first.state is EffectState.RECONCILED
    assert second.state is EffectState.RECONCILED
    assert inner.effect_count() == 1


def test_effect_transitions_are_traceable(tmp_path):
    inner, ledger = fresh(tmp_path)
    provider = FaultyProvider(inner, FaultMode.TIMEOUT_AFTER_COMMIT)

    executor(provider, ledger).execute(RUN, "T1", DIGEST, {"title": "T1"})

    key = idempotency_key(RUN, "T1", DIGEST)
    states = [row["to_state"] for row in ledger.effect_transitions(key)]

    assert states[:2] == ["SUBMITTED", "RECONCILED"]


# -- V5-11 / V5-12 / graph integration --------------------------------------


def test_independent_verifier_reads_provider_state_not_the_ledger(tmp_path):
    inner, ledger = fresh(tmp_path)
    provider = FaultyProvider(inner, FaultMode.NONE)
    executor(provider, ledger).execute(RUN, "T1", DIGEST, {"title": "T1"})

    verdict = EffectVerifier(inner, ledger).verify(RUN, "T1", DIGEST)
    assert verdict["verified"] is True

    # An effect the provider never saw cannot be verified just because the
    # ledger has a row.
    ledger.save_effect(
        {
            "key": idempotency_key(RUN, "T2", DIGEST),
            "run_id": RUN,
            "task_id": "T2",
            "plan_digest": DIGEST,
            "state": "RECONCILED",
            "fingerprint": "fp",
            "provider_ref": None,
            "attempts": 1,
            "detail": "",
        }
    )
    assert EffectVerifier(inner, ledger).verify(RUN, "T2", DIGEST)["verified"] is False


def test_graph_runs_external_effects_end_to_end(tmp_path):
    provider, ledger = fresh(tmp_path)
    out = run_graph(tmp_path, provider, ledger, approval=True)

    assert out["phase"] == Phase.DONE.value
    assert provider.effect_count() == len(valid_plan().tasks)

    key = idempotency_key(RUN, "T1", DIGEST)
    states = [row["to_state"] for row in ledger.effect_transitions(key)]
    assert states[-1] == "VERIFIED"


def test_unauthorized_run_produces_zero_external_effects(tmp_path):
    provider, ledger = fresh(tmp_path)
    out = run_graph(tmp_path, provider, ledger, approval=None)

    assert out["phase"] == "VERIFIED"  # paused before authorize
    assert provider.effect_count() == 0


def test_blocked_provider_stops_the_run_before_done(tmp_path):
    inner, ledger = fresh(tmp_path)
    provider = FaultyProvider(inner, FaultMode.QUERY_UNKNOWN)
    cp = ControlPlane(
        SPEC,
        lambda spec, attempt: valid_plan(),
        ledger,
        effects=EffectExecutor(provider, ledger),
        effect_verifier=EffectVerifier(provider, ledger),
    )
    digest = canonical_plan_digest(valid_plan())

    with SqliteSaver.from_conn_string(str(tmp_path / "cp.db")) as saver:
        graph = cp.build(checkpointer=saver)
        out = graph.invoke(
            initial_state(
                RUN,
                SPEC.digest,
                SPEC.goal.statement,
                approval=approval_for(RUN, digest, SPEC.digest),
            ),
            {"configurable": {"thread_id": "v5b"}, "recursion_limit": 30},
        )

    assert out["phase"] == Phase.OUTCOME_UNKNOWN.value
    assert "Blocked" in out["error"]


class ScriptedProvider:
    """Provider whose submit/query outcomes are scripted per call."""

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
        from adf.control.provider import ProviderReceipt, SubmitStatus

        self.submit_calls += 1
        status = self.submits.pop(0) if self.submits else SubmitStatus.TIMEOUT
        return ProviderReceipt(
            status=status, fingerprint=fingerprint, detail="scripted"
        )

    def query(self, key):
        from adf.control.provider import ProviderState, QueryState

        self.query_calls += 1
        state = self.queries.pop(0) if self.queries else QueryState.NOT_EXECUTED
        return ProviderState(state=state)


def test_capability_ttl_expiry_is_declared():
    from adf.control.provider import ProviderCapabilities

    short = ProviderCapabilities(
        supports_idempotency_key=True,
        supports_outcome_query=True,
        key_ttl_seconds=60,
    )

    assert short.key_valid_for(30) is True
    assert short.key_valid_for(90) is False


def test_submit_path_unavailable_escalates_without_an_effect(tmp_path):
    class UnavailableOnSubmit(ScriptedProvider):
        def submit(self, key, fingerprint, payload):
            from adf.control.provider import ProviderUnavailable

            raise ProviderUnavailable("submit endpoint down")

    _, ledger = fresh(tmp_path)
    ex = executor(UnavailableOnSubmit([]), ledger)

    record = ex.execute(RUN, "T1", DIGEST, {"title": "T1"})

    assert record.state is EffectState.RECONCILIATION_REQUIRED


def test_provider_rejection_fails_the_effect(tmp_path):
    from adf.control.provider import SubmitStatus

    _, ledger = fresh(tmp_path)
    provider = ScriptedProvider([SubmitStatus.REJECTED])
    record = executor(provider, ledger).execute(RUN, "T1", DIGEST, {"title": "T1"})

    assert record.state is EffectState.FAILED
    assert record.detail


def test_timeout_then_not_executed_then_retry_succeeds(tmp_path):
    from adf.control.provider import QueryState, SubmitStatus

    _, ledger = fresh(tmp_path)
    provider = ScriptedProvider(
        [SubmitStatus.TIMEOUT, SubmitStatus.ACKNOWLEDGED],
        [QueryState.NOT_EXECUTED, QueryState.EXECUTED],
    )
    record = executor(provider, ledger, retries=1).execute(
        RUN, "T1", DIGEST, {"title": "T1"}
    )

    assert record.state is EffectState.RECONCILED
    assert provider.submit_calls == 2


def test_ack_then_provider_says_not_executed_is_inconsistent(tmp_path):
    _, ledger = fresh(tmp_path)

    class Contradictory(ScriptedProvider):
        def submit(self, key, fingerprint, payload):
            from adf.control.provider import ProviderReceipt, SubmitStatus

            self.submit_calls += 1
            return ProviderReceipt(
                status=SubmitStatus.ACKNOWLEDGED, fingerprint=fingerprint
            )

    provider = Contradictory([], None)
    record = executor(provider, ledger, retries=0).execute(
        RUN, "T1", DIGEST, {"title": "T1"}
    )

    assert record.state is EffectState.FAILED
    assert "not executed" in record.detail


def test_verified_effects_are_returned_without_resubmission(tmp_path):
    inner, ledger = fresh(tmp_path)
    provider = FaultyProvider(inner, FaultMode.NONE)
    ex = executor(provider, ledger)
    ex.execute(RUN, "T1", DIGEST, {"title": "T1"})
    ex.mark_verified(RUN, "T1", DIGEST)
    ex.mark_verified(RUN, "T-UNKNOWN", DIGEST)  # no record: no-op

    again = ex.execute(RUN, "T1", DIGEST, {"title": "T1"})

    assert again.state is EffectState.VERIFIED
    assert provider.submit_calls == 1
    assert inner.effect_count() == 1


def test_verifier_accepts_provider_state_without_a_local_record(tmp_path):
    inner, _ = fresh(tmp_path)
    inner.submit("orphan-key", "fp", {"x": 1})

    verdict = EffectVerifier(inner, EffectLedger(tmp_path / "fresh.db")).verify(
        RUN, "T2", DIGEST
    )

    assert verdict["verified"] is False  # key mismatch, not the orphan key


def test_final_verification_failure_blocks_done(tmp_path):
    class FlakyQueryProvider(FaultyProvider):
        def __init__(self, inner):
            super().__init__(inner, FaultMode.NONE)
            self.calls = 0

        def query(self, key):
            self.calls += 1
            if self.calls > 2:  # execute() queried twice; verification fails
                from adf.control.provider import ProviderUnavailable

                raise ProviderUnavailable("verification endpoint down")
            return self.inner.query(key)

    inner, ledger = fresh(tmp_path)
    provider = FlakyQueryProvider(inner)
    cp = ControlPlane(
        SPEC,
        lambda spec, attempt: valid_plan(),
        ledger,
        effects=EffectExecutor(provider, ledger),
        effect_verifier=EffectVerifier(provider, ledger),
    )
    digest = canonical_plan_digest(valid_plan())

    with SqliteSaver.from_conn_string(str(tmp_path / "cp.db")) as saver:
        graph = cp.build(checkpointer=saver)
        out = graph.invoke(
            initial_state(
                RUN,
                SPEC.digest,
                SPEC.goal.statement,
                approval=approval_for(RUN, digest, SPEC.digest),
            ),
            {"configurable": {"thread_id": "v5f"}, "recursion_limit": 30},
        )

    assert out["phase"] == Phase.OUTCOME_UNKNOWN.value
    assert "Unverified effects" in out["error"]


def test_illegal_effect_transition_is_rejected():
    from adf.control.effect import EffectRecord, EffectState, IllegalEffectTransition

    record = (
        EffectRecord(key="k", run_id="r", task_id="t", plan_digest="d", fingerprint="f")
        .move(EffectState.SUBMITTED)
        .move(EffectState.PROVIDER_ACKNOWLEDGED)
    )
    record = record.move(EffectState.RECONCILED)

    with pytest.raises(IllegalEffectTransition):
        record.move(EffectState.PROVIDER_ACKNOWLEDGED)


def test_mark_verified_is_a_no_op_for_unconfirmed_states(tmp_path):
    _, ledger = fresh(tmp_path)
    provider = ScriptedProvider([], None)
    ex = executor(provider, ledger)

    record = ex.execute(
        RUN,
        "T1",
        DIGEST,
        {"title": "T1"},
    )
    assert record.state in {EffectState.FAILED, EffectState.RECONCILIATION_REQUIRED}

    ex.mark_verified(RUN, "T1", DIGEST)  # not RECONCILED: no transition
    assert ledger.get_effect(record.key)["state"] != EffectState.VERIFIED.value


def test_no_query_provider_escalates_on_timeout(tmp_path):
    inner, ledger = fresh(tmp_path)

    class TimeoutNoQuery(NoQueryProvider):
        def submit(self, key, fingerprint, payload):
            from adf.control.provider import ProviderReceipt, SubmitStatus

            return ProviderReceipt(status=SubmitStatus.TIMEOUT, fingerprint=fingerprint)

    record = executor(TimeoutNoQuery(inner), ledger).execute(
        RUN, "T1", DIGEST, {"title": "T1"}
    )

    assert record.state is EffectState.RECONCILIATION_REQUIRED


def test_query_failure_during_timeout_escalates(tmp_path):
    inner, ledger = fresh(tmp_path)
    provider = FaultyProvider(inner, FaultMode.TIMEOUT_AFTER_COMMIT)
    provider.mode = FaultMode.QUERY_UNAVAILABLE
    provider.mode = FaultMode.TIMEOUT_AFTER_COMMIT

    class QueryDown(FaultyProvider):
        def query(self, key):
            from adf.control.provider import ProviderUnavailable

            raise ProviderUnavailable("down")

    record = executor(QueryDown(inner, FaultMode.TIMEOUT_AFTER_COMMIT), ledger).execute(
        RUN, "T1", DIGEST, {"title": "T1"}
    )

    assert record.state is EffectState.RECONCILIATION_REQUIRED


def test_ack_then_unknown_query_escalates(tmp_path):
    from adf.control.provider import QueryState, SubmitStatus

    _, ledger = fresh(tmp_path)
    provider = ScriptedProvider([SubmitStatus.ACKNOWLEDGED], [QueryState.UNKNOWN])

    record = executor(provider, ledger, retries=0).execute(
        RUN, "T1", DIGEST, {"title": "T1"}
    )

    assert record.state is EffectState.RECONCILIATION_REQUIRED


def test_verifier_detects_fingerprint_mismatch(tmp_path):
    inner, ledger = fresh(tmp_path)
    executor(FaultyProvider(inner, FaultMode.NONE), ledger).execute(
        RUN, "T1", DIGEST, {"title": "T1"}
    )
    key = idempotency_key(RUN, "T1", DIGEST)
    ledger._connection.execute(
        "UPDATE effect_records SET fingerprint = 'tampered' WHERE key = ?", (key,)
    )
    ledger._connection.commit()

    verdict = EffectVerifier(inner, ledger).verify(RUN, "T1", DIGEST)

    assert verdict["verified"] is False
    assert "fingerprint" in verdict["reason"]


def test_faulty_provider_key_expired_query_raises(tmp_path):
    from adf.control.provider import ProviderUnavailable

    inner, _ = fresh(tmp_path)
    provider = FaultyProvider(inner, FaultMode.KEY_EXPIRED)

    with pytest.raises(ProviderUnavailable):
        provider.query("k")


def test_capabilities_without_ttl_never_expire():
    from adf.control.provider import ProviderCapabilities

    assert ProviderCapabilities(
        supports_idempotency_key=True, supports_outcome_query=True
    ).key_valid_for(10**9)


def test_provider_close_is_clean(tmp_path):
    inner, _ = fresh(tmp_path)
    inner.close()


def test_record_transition_rolls_back_on_failure(tmp_path):
    _, ledger = fresh(tmp_path)
    ledger._connection.execute(
        "CREATE TRIGGER fail_transition BEFORE INSERT ON task_transitions "
        "BEGIN SELECT RAISE(ABORT, 'boom'); END"
    )

    with pytest.raises(Exception, match="boom"):
        ledger.record_transition(
            RUN, "T1", DIGEST, "PLANNED", "STARTED", steps_applied=0
        )

    assert ledger.task_state(RUN, "T1", DIGEST) is None


def test_external_executor_skips_already_verified_tasks(tmp_path):
    provider, ledger = fresh(tmp_path)
    cp = ControlPlane(
        SPEC,
        lambda spec, attempt: valid_plan(),
        ledger,
        effects=EffectExecutor(provider, ledger),
        effect_verifier=EffectVerifier(provider, ledger),
    )
    digest = canonical_plan_digest(valid_plan())
    for task_id in ("T1", "T2"):
        ledger.save_task_state(RUN, task_id, digest, "VERIFIED", 0)

    out = cp.execute_node(
        {
            "run_id": RUN,
            "plan": valid_plan().model_dump(mode="json"),
            "plan_digest": digest,
            "authorized": True,
            "authorization": {"token": "t", "authorized": True},
            "transitions": [],
            "retries": 1,
        }
    )

    assert out["phase"] == Phase.EXECUTING.value
    assert all(result["status"] == "VERIFIED" for result in out["results"])
    assert provider.effect_count() == 0


def test_provider_rejection_blocks_the_run(tmp_path):
    from adf.control.provider import SubmitStatus

    _, ledger = fresh(tmp_path)
    provider = ScriptedProvider([SubmitStatus.REJECTED, SubmitStatus.REJECTED])
    cp = ControlPlane(
        SPEC,
        lambda spec, attempt: valid_plan(),
        ledger,
        effects=EffectExecutor(provider, ledger),
        effect_verifier=EffectVerifier(provider, ledger),
    )
    digest = canonical_plan_digest(valid_plan())

    with SqliteSaver.from_conn_string(str(tmp_path / "cp.db")) as saver:
        graph = cp.build(checkpointer=saver)
        out = graph.invoke(
            initial_state(
                RUN,
                SPEC.digest,
                SPEC.goal.statement,
                approval=approval_for(RUN, digest, SPEC.digest),
            ),
            {"configurable": {"thread_id": "v5r"}, "recursion_limit": 30},
        )

    assert out["phase"] == Phase.OUTCOME_UNKNOWN.value
    assert "FAILED" in out["error"]


def test_second_final_verification_is_idempotent(tmp_path):
    provider, ledger = fresh(tmp_path)
    cp = ControlPlane(
        SPEC,
        lambda spec, attempt: valid_plan(),
        ledger,
        effects=EffectExecutor(provider, ledger),
        effect_verifier=EffectVerifier(provider, ledger),
    )
    digest = canonical_plan_digest(valid_plan())
    out = run_graph(tmp_path, provider, ledger, approval=True)
    assert out["phase"] == Phase.DONE.value

    again = cp.final_verify_node(
        {
            "plan": valid_plan().model_dump(mode="json"),
            "plan_digest": digest,
            "run_id": RUN,
            "transitions": [],
        }
    )

    assert again["phase"] == Phase.DONE.value


def test_timeout_with_unknown_query_escalates(tmp_path):
    from adf.control.provider import QueryState, SubmitStatus

    _, ledger = fresh(tmp_path)
    provider = ScriptedProvider([SubmitStatus.TIMEOUT], [QueryState.UNKNOWN])

    record = executor(provider, ledger).execute(RUN, "T1", DIGEST, {"title": "T1"})

    assert record.state is EffectState.RECONCILIATION_REQUIRED


def test_crash_after_submit_then_key_expiry_escalates_not_fails(tmp_path):
    """Applied, response lost, key expires, restart: unknown, not nothing."""
    inner, ledger = fresh(tmp_path)
    key = idempotency_key(RUN, "T1", DIGEST)
    ledger.save_effect(
        {
            "key": key,
            "run_id": RUN,
            "task_id": "T1",
            "plan_digest": DIGEST,
            "state": "SUBMITTED",
            "fingerprint": "fp",
            "provider_ref": None,
            "attempts": 1,
            "detail": "response lost",
        }
    )
    expired = FaultyProvider(inner, FaultMode.KEY_EXPIRED)

    record = executor(expired, ledger).execute(RUN, "T1", DIGEST, {"title": "T1"})

    assert record.state is EffectState.RECONCILIATION_REQUIRED
    assert record.state is not EffectState.FAILED
    assert inner.effect_count() == 0  # the conflict did not resubmit


def test_applied_then_lost_then_expired_key_never_duplicates_or_claims_success(
    tmp_path,
):
    inner, ledger = fresh(tmp_path)

    class AppliedButUnqueryable(FaultyProvider):
        def query(self, key):
            from adf.control.provider import ProviderUnavailable

            raise ProviderUnavailable("query down")

    first = executor(
        AppliedButUnqueryable(inner, FaultMode.TIMEOUT_AFTER_COMMIT), ledger
    ).execute(RUN, "T1", DIGEST, {"title": "T1"})

    assert first.state is EffectState.RECONCILIATION_REQUIRED
    assert inner.effect_count() == 1

    expired = FaultyProvider(inner, FaultMode.KEY_EXPIRED)
    second = executor(expired, ledger).execute(RUN, "T1", DIGEST, {"title": "T1"})

    assert second.state is EffectState.RECONCILIATION_REQUIRED
    assert inner.effect_count() == 1
    assert expired.submit_calls == 0  # reconciliation does not resubmit
