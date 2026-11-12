"""W6-S13-R1 regression tests; one or more per Claude finding. Deterministic,
no live calls."""

import json
from pathlib import Path

import pytest

from adf.evaluation.preregistration import (
    external_anchor,
    freeze,
    load_and_verify,
)
from adf.evaluation.raw_capture import capture
from adf.evaluation.raw_store import ImmutableRawStore
from adf.governance.claim_ceiling import validate_claim
from adf.governance.cost_accounting import BillingReconciliation
from adf.governance.output_classification import (
    EMPTY_OUTPUT,
    INCONCLUSIVE,
    INVALID_PLAN,
    PROVIDER_ERROR,
    REFUSAL,
    TRUNCATED,
    VALID_PLAN,
    classify_raw,
)

S13 = Path("evidence/week6/s13")
ROOT = Path(__file__).resolve().parents[1]


def _artifact(run_id, text="PLAN task A depends B"):
    return capture(
        lambda: text,
        run_id,
        "baseline",
        "spec123",
        "deepseek-flash",
        {"temperature": 0},
    )


# --- B2: classification must not be inferred from latency/cost alone ----------
def test_classifier_has_no_latency_or_cost_parameter():
    import inspect

    sig = inspect.signature(classify_raw)

    assert "latency" not in sig.parameters
    assert "cost" not in sig.parameters


def test_absent_bytes_is_inconclusive_never_reclassified():
    assert classify_raw(None)[0] == INCONCLUSIVE


def test_output_taxonomy_covers_expected_signals():
    assert classify_raw(b"", extracted=False)[0] == EMPTY_OUTPUT
    assert classify_raw(b"cannot complete this task", extracted=False)[0] == REFUSAL
    assert classify_raw(b"then <|endoftext|>", extracted=False)[0] == TRUNCATED
    assert (
        classify_raw(
            b"candidate improves planner quality due to explicit deps",
            extracted=True,
            validated=True,
        )[0]
        == VALID_PLAN
    )
    assert (
        classify_raw(b"PLAN task X", extracted=True, validated=False)[0] == INVALID_PLAN
    )
    assert classify_raw(b"x", provider_error=True)[0] == PROVIDER_ERROR


def test_extraction_failure_requires_complete_looking_output():
    # an EXTRACTION_FAILURE is only assigned when raw output looks complete
    assert classify_raw(b"# TASK plan", extracted=False)[0] == INCONCLUSIVE


# --- B3: run-scoped immutable store ------------------------------------------
def test_identical_outputs_from_distinct_runs_are_both_retained(tmp_path):
    store = ImmutableRawStore(tmp_path)

    store.write(_artifact("run-1", "same"))
    store.write(_artifact("run-2", "same"))

    assert store.raw_dir.joinpath("run-1.raw").exists()
    assert store.raw_dir.joinpath("run-2.raw").exists()
    assert store.verify_chain()


def test_no_overwrite_of_an_existing_run_id(tmp_path):
    store = ImmutableRawStore(tmp_path)
    store.write(_artifact("run-1"))

    with pytest.raises(FileExistsError):
        store.write(_artifact("run-1", "DIFFERENT"))


def test_tampering_raw_content_is_detected(tmp_path):
    store = ImmutableRawStore(tmp_path)
    store.write(_artifact("run-1"))
    (tmp_path / "raw" / "run-1.raw").write_text("tampered")

    assert store.verify_artifact("run-1") is False
    assert store.verify_chain() is False


# --- M6: corrected cost accounting -------------------------------------------
def test_corrected_s12_cost_reverses_prior_advantage():
    rec = json.loads((S13 / "correction-record.json").read_text())["cost_accounting"]
    base = rec["per_arm_corrected"]["baseline"]["cost_per_accepted_task_usd"]
    cand = rec["per_arm_corrected"]["candidate"]["cost_per_accepted_task_usd"]

    assert base is not None and cand is not None
    assert cand > base  # candidate marginally MORE expensive under corrected formula
    assert rec["billing_reconciliation"]["billing_reconciled"] is False


def test_arithmetic_is_not_billing_reconciliation():
    rr = BillingReconciliation()
    rr.record_arithmetic(True)

    assert rr.arithmetic_reconciled is True
    assert rr.billing_reconciled is False


# --- M7: externally anchored pre-registration --------------------------------
def test_freeze_refuses_overwrite_and_invalid_document(tmp_path):
    freeze({"n": 3}, tmp_path / "p.json")
    with pytest.raises(FileExistsError):
        freeze({"n": 3}, tmp_path / "p.json")
    with pytest.raises(ValueError):
        freeze({}, tmp_path / "q.json")


def test_load_and_verify_rejects_wrong_external_anchor(tmp_path):
    p = tmp_path / "p.json"
    freeze({"n": 3}, p)
    dig = external_anchor(p)
    assert (tmp_path / "p.sha256").read_text().strip() == dig

    load_and_verify(p, anchor=dig)
    with pytest.raises(ValueError):
        load_and_verify(p, anchor="deadbeef")


def test_load_and_verify_rejects_non_object_envelope(tmp_path):
    (tmp_path / "bad.json").write_text("[1,2,3]")
    with pytest.raises(ValueError):
        load_and_verify(tmp_path / "bad.json")


# --- M8: claim ceiling -------------------------------------------------------
def test_claim_ceiling_blocks_unsupported_claims():
    allowed, why = validate_claim("candidate improves planner quality")

    assert allowed is False
    assert why and "planner quality" in why[0]


def test_claim_ceiling_allows_descriptive_counts():
    allowed, _ = validate_claim("per-axis counts: baseline 2/3 valid, candidate 3/3")

    assert allowed is True


# --- G-R1: offline-only, S12 ledger preserved --------------------------------
def test_correction_record_preserves_original_ledger():
    src = json.loads((ROOT / "evidence/week6/s12/records.json").read_text())
    assert len(src) == 24
    assert {"baseline", "candidate"} == {r["arm"] for r in src}
