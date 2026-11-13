"""S13-R3 Phase B Integration gate (offline): evidence-chain end-to-end verification.

B-Integration builds a synthetic execution through the REAL persisted components
(immutable raw store, provider receipt bound to CAPTURED meta, real witness, sealed
lifecycle, content-addressed image manifest) and re-examines the bundle with an
independent verifier that receives only raw evidence + an independently-held trust
pin and known-request set — never a producer PASS summary.

Objectives covered here: 1 (end-to-end capture), 2 (independent reconstruction),
3 (reject correctly-structured but wrongly-signed receipt), 4 (reject replay and
receipts bound to a different request/model/completion), 5 (reject image-manifest,
runtime and trust-root tamper). Objective 6 (crash simulation) and 7 (clean-env
reproduction) are the follow-up commit.
"""

import hashlib

import pytest

from adf.governance.provider_receipt import (
    ProviderReceipt,
    independent_verify_captured,
)
from adf.governance.runtime_image import ContentImage
from adf.integration.evgate import build_bundle, verify


def _trust_pin(image_manifest: dict[str, str]) -> str:
    """Independent re-derivation of the image-manifest pin (mirrors verify())."""
    return hashlib.sha256(
        "\n".join(f"{k}={v}" for k, v in sorted(image_manifest.items())).encode()
    ).hexdigest()


IMAGE = {"src/adf/governance/claims_gate.py": "0" * 64}
SECRET = b"bint-secret"  # provider verification secret supplied to the verifier


@pytest.fixture
def bundle():
    manifest = IMAGE
    b, arts = build_bundle(
        run_id="run-bint-1",
        request_id="req-bint-1",
        model_snapshot="snap-1",
        provider_secret=SECRET,
        image_manifest=manifest,
    )
    return b, arts, _trust_pin(manifest), SECRET


def test_o1_end_to_end_capture_is_consumable(bundle):
    b, arts, pin, secret = bundle
    result = verify(b, pin, provider_secret=secret)
    assert result.ok is True
    expected = {
        "RAW_DIGEST",
        "RECEIPT_BOUND",
        "NO_REPLAY",
        "WITNESSED",
        "RECEIPT_SIGNED",
    }
    assert expected <= {v.id for v in result.verdicts}
    # the persisted raw store really holds the bytes that the digest claims
    assert arts["store"].verify_artifact(b.run_id) is True


def test_o2_independent_reconstruction_does_not_trust_stored_fields(bundle):
    """The verifier recomputes the digest from the raw BYTES, not from the stored
    `raw_digest` field. Mutating the bytes while leaving the field unchanged must
    flip the verdict — proving the producer's recorded digest is never trusted."""
    b, _arts, pin, secret = bundle
    assert verify(b, pin, provider_secret=secret).ok is True

    # tamper the underlying bytes only; keep the stored digest field intact
    import base64

    b2 = b.__class__(
        run_id=b.run_id,
        request_id=b.request_id,
        model_snapshot=b.model_snapshot,
        completion_raw_b64=base64.b64encode(b"different-plan").decode(),
        raw_digest=b.raw_digest,  # unchanged claimed digest
        plan_digest=b.plan_digest,
        receipt=b.receipt,
        witness=b.witness,
        evidence_records=b.evidence_records,
        image_manifest=b.image_manifest,
        store_manifest_anchor=b.store_manifest_anchor,
    )
    r = verify(b2, pin, provider_secret=secret)
    assert r.ok is False
    assert r.fail("RAW_DIGEST") is not None


def test_o3_forged_signature_rejected_by_integration_verify(bundle):
    """F1: the replay-objective O3 check MUST be exercised by evgate.verify()
    directly. A correctly-structured receipt (right request/model, hash of the real
    bytes) whose SIGNATURE is forged must NOT pass at the integration layer."""
    b, _arts, pin, secret = bundle
    import base64

    raw_bytes = base64.b64decode(b.completion_raw_b64.encode())
    forged = ProviderReceipt(
        request_id=b.request_id,
        model_snapshot=b.model_snapshot,
        completion_hash=hashlib.sha256(raw_bytes).hexdigest(),
        signature="0" * 64,  # structurally complete, signature forged
    )
    b_forged = b.__class__(
        run_id=b.run_id,
        request_id=b.request_id,
        model_snapshot=b.model_snapshot,
        completion_raw_b64=b.completion_raw_b64,
        raw_digest=b.raw_digest,
        plan_digest=b.plan_digest,
        receipt={"provider_receipt": forged.__dict__},
        witness=b.witness,
        evidence_records=b.evidence_records,
        image_manifest=b.image_manifest,
        store_manifest_anchor=b.store_manifest_anchor,
    )
    # integration-level rejection (the review's F1 requirement)
    r = verify(b_forged, pin, provider_secret=secret)
    assert r.ok is False
    assert r.fail("RECEIPT_SIGNED") is not None
    # component cross-check stays true (both gates agree)
    assert (
        independent_verify_captured(
            {"provider_receipt": forged.__dict__}, raw_bytes, secret
        ).valid
        is False
    )


def test_o3_missing_provider_secret_fails_closed(bundle):
    """F1: without the provider verification secret the verifier CANNOT confirm a
    signature; it must not mark the receipt signed — fail closed, not assume."""
    b, _arts, pin, _secret = bundle
    r = verify(b, pin)  # no provider_secret
    assert r.ok is False
    assert r.fail("RECEIPT_SIGNED") is not None


def test_o4_replayed_request_id_rejected(bundle):
    """The replay guard uses an independently-held set of already-seen request ids,
    not anything in the bundle — a previously-seen id must be rejected."""
    b, _arts, pin, secret = bundle
    assert (
        verify(b, pin, provider_secret=secret, known_request_ids=frozenset()).ok is True
    )
    r = verify(
        b, pin, provider_secret=secret, known_request_ids=frozenset({b.request_id})
    )
    assert r.ok is False
    assert r.fail("NO_REPLAY") is not None


def test_o4_receipt_bound_to_different_model_or_completion_rejected(bundle):
    b, _arts, pin, secret = bundle
    # bind to a different completion: request_id/model unchanged, hash of other bytes
    other = hashlib.sha256(b"other-completion").hexdigest()
    b2 = b.__class__(
        run_id=b.run_id,
        request_id=b.request_id,
        model_snapshot=b.model_snapshot,
        completion_raw_b64=b.completion_raw_b64,
        raw_digest=b.raw_digest,
        plan_digest=b.plan_digest,
        receipt={
            "provider_receipt": {
                "request_id": b.request_id,
                "model_snapshot": b.model_snapshot,
                "completion_hash": other,
                "signature": "0" * 64,
            }
        },
        witness=b.witness,
        evidence_records=b.evidence_records,
        image_manifest=b.image_manifest,
        store_manifest_anchor=b.store_manifest_anchor,
    )
    r = verify(b2, pin, provider_secret=secret)
    assert r.ok is False
    assert r.fail("RECEIPT_BOUND") is not None


def test_o5_image_manifest_not_pinned_in_trust_root_rejected(bundle):
    b, _arts, _pin, secret = bundle
    # correct manifest bytes but the independently-held trust pin disagrees
    wrong_pin = "5" * 64
    r = verify(b, wrong_pin, provider_secret=secret)
    assert r.ok is False
    assert r.fail("IMAGE_PINNED") is not None


def test_o5_runtime_tamper_rejected_via_content_image():
    """Compose with the slice-2B runtime check: a mutated pinned module must refuse."""
    good = b"x=1\n"
    img = ContentImage({"mod.py": hashlib.sha256(good).hexdigest()})
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "mod.py"
        p.write_bytes(good)
        assert img.load(Path(d), "mod.py") == good
        p.write_bytes(b"x=2\n")  # tamper after manifest
        with pytest.raises(RuntimeError, match="do not match"):
            img.load(Path(d), "mod.py")


def test_verifier_does_not_consume_producer_pass(bundle):
    """The added acceptance condition: verify() derives everything from bundle +
    independent trust material. A producer-supplied 'pass' field must be ignored —
    the raw capture carries no such field, and a bundle that lacks witness coverage
    fails even if the data 'looks' sealed."""
    b, _arts, pin, secret = bundle
    # strip witness coverage while keeping the same sealed-looking lifecycle
    b2 = b.__class__(
        run_id=b.run_id,
        request_id=b.request_id,
        model_snapshot=b.model_snapshot,
        completion_raw_b64=b.completion_raw_b64,
        raw_digest=b.raw_digest,
        plan_digest=b.plan_digest,
        receipt=b.receipt,
        witness=[],  # no seal anchored
        evidence_records=b.evidence_records,
        image_manifest=b.image_manifest,
        store_manifest_anchor=b.store_manifest_anchor,
    )
    r = verify(b2, pin, provider_secret=secret)
    assert r.ok is False
    assert r.fail("WITNESSED") is not None


def test_f2_fabricated_tail_rejected_by_integration_verify(bundle):
    """F2: a producer-fabricated TAIL must NOT satisfy the witness check. The TAIL
    must match the recomputed chain anchor; an arbitrary anchor fails even though a
    TAIL-tagged entry is present and the lifecycle reached SEAL."""
    b, _arts, pin, secret = bundle
    fabricated = list(b.witness)
    fabricated[-1] = {"tag": "TAIL", "value": "ARBITRARY_FALSE_ANCHOR"}
    b2 = b.__class__(
        run_id=b.run_id,
        request_id=b.request_id,
        model_snapshot=b.model_snapshot,
        completion_raw_b64=b.completion_raw_b64,
        raw_digest=b.raw_digest,
        plan_digest=b.plan_digest,
        receipt=b.receipt,
        witness=fabricated,  # a TAIL is present, but it is not the chain anchor
        evidence_records=b.evidence_records,
        image_manifest=b.image_manifest,
        store_manifest_anchor=b.store_manifest_anchor,
    )
    r = verify(b2, pin, provider_secret=secret)
    assert r.ok is False
    assert r.fail("WITNESSED") is not None


def test_verifier_no_pending_nor_seal_evidences_partial():
    """A bundle carrying only PENDING (never reached SEAL) must not pass."""
    from adf.integration.evgate import Bundle

    b = Bundle(
        run_id="partial",
        request_id="req-partial",
        model_snapshot="snap",
        completion_raw_b64="eA==",  # "x"
        raw_digest=hashlib.sha256(b"x").hexdigest(),
        plan_digest=None,
        receipt={},
        witness=[],
        evidence_records=[("partial", 1, "PENDING")],
        image_manifest=IMAGE,
        store_manifest_anchor=None,
    )
    r = verify(b, _trust_pin(IMAGE))
    assert r.ok is False
    assert r.fail("RECEIPT_SIGNED") is not None
    assert r.fail("WITNESSED") is not None
    assert r.fail("LIFECYCLE") is not None


# ==== B-Integration Task 2: crash simulation (O6) + clean-env reproduction (O7)


def test_o6_crash_between_capture_and_seal_reconciles_to_aborted(tmp_path):
    """A crash AFTER capture/verification but BEFORE sealing must be reconciled to
    an ABORTED terminal by the durable log, and the sealed bundle must never be
    handed a phantom SEALED record the crash never produced."""
    from adf.control.crash_recovery import DurablePaLog
    from adf.control.evidence_lifecycle import (
        ABORTED,
        CAPTURED,
        PENDING,
        SEALED,
        VERIFIED,
    )

    log = DurablePaLog(tmp_path / "pa.log")
    log.append("u1", 1, PENDING)
    log.append("u1", 2, CAPTURED)
    log.append("u1", 3, VERIFIED)  # crash happens here: no SEALED lands

    log.truncate_last()  # simulate a torn write (crash before SEALED)
    log.load()
    log.reconcile()

    # the durable log forecloses the missing terminal; history stays intact
    assert any(unit == "u1" for unit in log.recovered)
    assert log.chain_ok() is True
    u1 = [s for _e, unit, _a, s in log.records if unit == "u1"]
    assert u1[-1] == ABORTED
    assert SEALED not in u1


def test_o6_verifier_rejects_a_crashed_unsealed_run():
    """The independent verifier must not pass a run whose chain never reaches SEAL
    (the crash case), even when the earlier capture bytes are pristine."""
    from adf.integration.evgate import Bundle

    raw = b"PLAN crashed"
    b = Bundle(
        run_id="crashed",
        request_id="req-crashed",
        model_snapshot="snap",
        completion_raw_b64=_b64str(raw),
        raw_digest=hashlib.sha256(raw).hexdigest(),
        plan_digest=None,
        receipt={
            "provider_receipt": {
                "request_id": "req-crashed",
                "model_snapshot": "snap",
                "completion_hash": hashlib.sha256(raw).hexdigest(),
                "signature": "0" * 64,
            }
        },
        witness=[{"tag": "TAIL", "value": "a"}],
        evidence_records=[("crashed", 1, "PENDING"), ("crashed", 2, "CAPTURED")],
        image_manifest=IMAGE,
        store_manifest_anchor=None,
    )
    r = verify(b, _trust_pin(IMAGE))
    assert r.ok is False
    assert r.fail("LIFECYCLE") is not None  # never sealed
    assert "SEALED" not in {v.id for v in r.verdicts if v.passed}  # no phantom seal


def test_o7_clean_environment_reproduces_identical_bundle_and_digest():
    """Rebuilding the SAME synthetic execution in a clean (fresh temp) environment
    must reproduce the identical evidence bundle and verify identically — a full
    digest-reproduction guarantee, not a one-off."""
    manifest = IMAGE
    b1, _s1 = build_bundle(
        run_id="run-repro",
        request_id="req-repro",
        model_snapshot="snap-1",
        provider_secret=b"bint-secret",
        image_manifest=manifest,
    )
    b2, _s2 = build_bundle(
        run_id="run-repro",
        request_id="req-repro",
        model_snapshot="snap-1",
        provider_secret=b"bint-secret",
        image_manifest=manifest,
    )

    # identical raw facts -> identical bundles (deterministic build)
    assert b1.run_id == b2.run_id
    assert b1.completion_raw_b64 == b2.completion_raw_b64
    assert b1.raw_digest == b2.raw_digest
    assert b1.plan_digest == b2.plan_digest
    assert b1.receipt == b2.receipt
    assert b1.witness == b2.witness
    assert b1.evidence_records == b2.evidence_records
    assert b1.image_manifest == b2.image_manifest

    # identical verdicts from independent trust material -> reproducible gate
    r1 = verify(b1, _trust_pin(manifest), provider_secret=SECRET)
    r2 = verify(b2, _trust_pin(manifest), provider_secret=SECRET)
    assert r1.ok is True and r2.ok is True
    assert [(v.id, v.passed) for v in r1.verdicts] == [
        (v.id, v.passed) for v in r2.verdicts
    ]


def _b64str(b: bytes) -> str:
    import base64

    return base64.b64encode(b).decode()
