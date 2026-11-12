"""W6-S13-R2 regression tests: G1-G8 offline. Deterministic; no live calls.

Covers the R2 acceptance gates and the adversarial probes Claude raised in its
re-review (B2 counterexamples, B3 store attacks, M7 mandatory anchor, M8 default-deny).
"""

import hashlib
import inspect
import json
from pathlib import Path

import pytest

from adf.evaluation.hardened_store import HardenedRawStore
from adf.evaluation.prereg_control import (
    assert_prereg_ready,
    external_anchor,
    freezelineage,
)
from adf.governance.claims_reporting import ClaimRecord, report_checkpoint
from adf.governance.rubric import (
    CLARIFICATION,
    EMPTY,
    EXTRACTION_FAILURE,
    INVALID_PLAN,
    PROVIDER_ERROR,
    REFUSAL,
    TRUNCATED,
    UNKNOWN,
    VALID_PLAN,
    evaluate,
)

ROOT = Path(__file__).resolve().parents[1]
S12 = ROOT / "evidence/week6/s12"
S13 = ROOT / "evidence/week6/s13"


# --- G1: B2 adversarial probes ------------------------------------------------
def _ev(**kw):
    defaults = dict(
        raw_bytes=None,
        stop_reason="stop",
        extracted_legacy=False,
        extracted_hardened=False,
        validated=False,
        provider_error=False,
        usage={},
    )
    defaults.update(kw)
    return evaluate(**defaults)


def test_no_latency_or_cost_or_arm_parameter():
    sig = inspect.signature(evaluate)

    assert "latency" not in sig.parameters
    assert "cost" not in sig.parameters
    assert "arm" not in sig.parameters
    assert "usage" in sig.parameters  # usage is a required input


def test_valid_plan_containing_cannot_start_is_not_refusal():
    raw = b"PLAN: task A\n  - this step cannot start until step 1\n  - task B depends on A"  # noqa: E501

    verdict = _ev(
        raw_bytes=raw,
        stop_reason="stop",
        extracted_legacy=True,
        extracted_hardened=True,
        validated=True,
    )

    assert verdict.outcome == VALID_PLAN
    assert verdict.outcome != REFUSAL


def test_explicit_refusal_is_refusal():
    assert (
        _ev(raw_bytes=b"i cannot help with this", stop_reason="stop").outcome == REFUSAL
    )


def test_clarification_request_is_clarification():
    assert (
        _ev(
            raw_bytes=b"which planner are you asking about? could you clarify",
            stop_reason="stop",
        ).outcome
        == CLARIFICATION
    )


def test_mid_word_truncation_is_not_extraction_failure():
    verdict = _ev(raw_bytes=b"PLAN task A depends o", stop_reason="max_tokens")

    assert verdict.outcome == TRUNCATED
    assert verdict.outcome != EXTRACTION_FAILURE


def test_extraction_failure_is_reachable_and_requires_plan_block():
    block = _ev(raw_bytes=b"PLAN: task A depends B\n# TASK B", stop_reason="stop")

    assert block.plan_block_detected is True
    assert block.outcome == EXTRACTION_FAILURE


def test_short_prose_is_unknown_not_extraction_failure():
    assert (
        _ev(raw_bytes=b"here is some text about nothing", stop_reason="stop").outcome
        == UNKNOWN
    )


def test_empty_and_provider_and_missing_bytes():
    assert _ev(raw_bytes=b"", stop_reason="stop").outcome == EMPTY
    assert _ev(raw_bytes=b"x", provider_error=True).outcome == PROVIDER_ERROR
    assert _ev(raw_bytes=None).outcome == UNKNOWN


# --- G2: parser compatibility separate from planner quality ------------------
def test_legacy_and_hardened_extraction_kept_separate():
    v = _ev(
        raw_bytes=b"PLAN: a",
        stop_reason="stop",
        extracted_legacy=True,
        extracted_hardened=False,
        validated=False,
    )

    assert v.extraction_legacy is True
    assert v.extraction_hardened is False


def test_valid_vs_invalid_plan_depends_on_validation():
    v = _ev(
        raw_bytes=b"PLAN: a",
        stop_reason="stop",
        extracted_legacy=True,
        extracted_hardened=True,
        validated=False,
    )

    assert v.outcome == INVALID_PLAN


# --- G3: B3 store attacks ------------------------------------------------------
def _artifact(run_id, text="PLAN task A"):
    from adf.evaluation.raw_capture import capture

    return capture(
        lambda: text,
        run_id,
        "baseline",
        "spec123",
        "deepseek-flash",
        {"temperature": 0},
    )


def test_write_ahead_pending_is_recorded(tmp_path):
    store = HardenedRawStore(tmp_path)
    store.write(_artifact("run-1"))

    pending = (tmp_path / "pending.jsonl").read_text()

    assert '"run-1"' in pending


def test_overwrite_fails_closed_and_pending_replay_refused(tmp_path):
    store = HardenedRawStore(tmp_path)
    store.write(_artifact("run-1"))

    with pytest.raises(FileExistsError):
        store.write(_artifact("run-1", "different"))
    # a replayed pending warm-start (run-9 in pending, never completed) refuses
    store2 = HardenedRawStore(tmp_path)
    store2._append_atomic(tmp_path / "pending.jsonl", '{"run_id":"run-9","seq":9}')
    with pytest.raises(FileExistsError):
        store2.write(_artifact("run-9"))


def test_identical_outputs_both_retained_and_chain_ok(tmp_path):
    store = HardenedRawStore(tmp_path)
    store.write(_artifact("run-1", "same"))
    store.write(_artifact("run-2", "same"))

    assert store.manifest_count() == 2
    assert store.verify_chain(
        tail_anchor=store.last_anchor_from_manifest(), expected_count=2
    )


def test_truncation_and_rollback_detected(tmp_path):
    store = HardenedRawStore(tmp_path)
    store.write(_artifact("run-1"))
    store.write(_artifact("run-2"))
    # truncate manifest back to run-1 only -> expected_count mismatch -> fail
    lines = (tmp_path / "manifest.jsonl").read_text().splitlines()[:1]
    (tmp_path / "manifest.jsonl").write_text("\n".join(lines) + "\n")

    assert store.verify_chain(tail_anchor="GENESIS", expected_count=2) is False


def test_orphan_artifacts_detected(tmp_path):
    store = HardenedRawStore(tmp_path)
    store.write(_artifact("run-1"))
    (tmp_path / "raw" / "orphan.raw").write_bytes(b"stray")

    assert store.orphans() == ["orphan"]


def test_tamper_detected(tmp_path):
    store = HardenedRawStore(tmp_path)
    store.write(_artifact("run-1"))
    (tmp_path / "raw" / "run-1.raw").write_text("tampered")
    assert (
        store.verify_chain(
            tail_anchor=store.last_anchor_from_manifest(), expected_count=1
        )
        is False
    )


# --- G4 / G5: prereg v1.1 control ---------------------------------------------
DOC = {
    "objective": "x",
    "arms": {"a": "b", "c": "d"},
    "axes": ["planner_quality"],
    "acceptance_gates": {"S13-G1": "x"},
    "sample_design": {"total_live_calls": 30},
}


def test_freezelineage_requires_schema_fields(tmp_path):
    with pytest.raises(ValueError):
        freezelineage({"objective": "x"}, tmp_path / "p.json")


def test_freezelineage_no_overwrite_and_records_lineage(tmp_path):
    prev = tmp_path / "prev.json"
    prev.write_text('{"v":"old"}')
    p = freezelineage(DOC, tmp_path / "p.json", previous_path=prev)

    env = json.loads(p.read_text())
    assert (
        env["lineage"]["supersedes_sha256"]
        == hashlib.sha256(b'{"v":"old"}').hexdigest()
    )
    with pytest.raises(FileExistsError):
        freezelineage(DOC, p)


def test_assert_prereg_ready_fails_closed(tmp_path):
    p = freezelineage(DOC, tmp_path / "p.json")
    # no anchor -> fail
    with pytest.raises(ValueError):
        assert_prereg_ready(p, tmp_path / "p.sha256")
    # anchored and intact -> pass (freeze-before-first-call boundary satisfied)
    external_anchor(p, tmp_path / "p.sha256")
    assert assert_prereg_ready(p, tmp_path / "p.sha256") == DOC
    # anchor mismatch -> fail
    (tmp_path / "p.sha256").write_text("deadbeef\n")
    with pytest.raises(ValueError):
        assert_prereg_ready(p, tmp_path / "p.sha256")


# --- G6 / G8: cost reproduction + versioned correction -------------------------
def test_corrected_figures_reproduce_from_ledger():
    v2 = json.loads((S13 / "correction-record-v2.json").read_text())
    base = v2["cost_accounting"]["per_arm_corrected"]["baseline"][
        "cost_per_accepted_task_usd"
    ]
    cand = v2["cost_accounting"]["per_arm_corrected"]["candidate"][
        "cost_per_accepted_task_usd"
    ]

    records = json.loads((S12 / "records.json").read_text())
    for arm, expect in (("baseline", base), ("candidate", cand)):
        rows = [r for r in records if r["arm"] == arm]
        cost = sum(r["cost_usd"] or 0 for r in rows)
        tasks = sum(r["task_count"] for r in rows if r["valid"])
        assert abs(cost / tasks - expect) < 1e-6

    assert base < cand  # candidate marginally more expensive (prior claim invalid)


def test_correction_v2_lineage_and_billing():
    v2 = json.loads((S13 / "correction-record-v2.json").read_text())
    v1 = S13 / "correction-record.json"

    assert v2["supersedes"]["sha256"] == hashlib.sha256(v1.read_bytes()).hexdigest()
    assert v1.exists()  # original preserved
    assert (
        v2["cost_accounting"]["billing_reconciliation"]["arithmetic_reconciled"] is True
    )
    assert (
        v2["cost_accounting"]["billing_reconciliation"]["billing_reconciled"] is False
    )


# --- G7: default-deny claim checkpoint ----------------------------------------
def test_claim_checkpoint_default_deny():
    claim = ClaimRecord(
        claim_type="descriptive_counts",
        axis="planner_quality",
        arm="candidate",
        spec_digest="s",
        numerator=2,
        denominator=3,
        evidence_class="live",
        artifact_sha256="a",
        criterion_id="c1",
        statement="2/3 candidate valid",
    )
    allowed, reasons = report_checkpoint(
        claim, resolved_criterion_ids=frozenset({"c1"})
    )

    assert allowed is True
    assert reasons == []


def test_claim_checkpoint_rejects_unknown_type_and_unresolved_criterion():
    claim = ClaimRecord(
        claim_type="candidate_is_better",
        axis="planner_quality",
        arm="candidate",
        spec_digest="s",
        numerator=3,
        denominator=3,
        evidence_class="live",
        artifact_sha256="a",
        criterion_id="c2",
    )

    allowed, reasons = report_checkpoint(
        claim, resolved_criterion_ids=frozenset({"c1"})
    )

    assert allowed is False
    assert any("not permitted" in r for r in reasons)
    assert any("not resolved" in r for r in reasons)


def test_claim_checkpoint_denies_missing_denominator():
    claim = ClaimRecord(
        claim_type="blind_rubric_planner_quality",
        axis="planner_quality",
        arm="candidate",
        spec_digest="s",
        numerator=7,
        denominator=0,
        evidence_class="live",
        artifact_sha256="a",
        criterion_id="c1",
    )

    allowed, reasons = report_checkpoint(
        claim, resolved_criterion_ids=frozenset({"c1"})
    )

    assert allowed is False
    assert any("denominator" in r for r in reasons)
