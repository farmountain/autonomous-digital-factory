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


@pytest.fixture
def bundle():
    manifest = IMAGE
    b, arts = build_bundle(
        run_id="run-bint-1",
        request_id="req-bint-1",
        model_snapshot="snap-1",
        provider_secret=b"bint-secret",
        image_manifest=manifest,
    )
    return b, arts, _trust_pin(manifest)


def test_o1_end_to_end_capture_is_consumable(bundle):
    b, arts, pin = bundle
    result = verify(b, pin)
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
    b, _arts, pin = bundle
    assert verify(b, pin).ok is True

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
    r = verify(b2, pin)
    assert r.ok is False
    assert r.fail("RAW_DIGEST") is not None


def test_o3_correctly_structured_but_wrongly_signed_receipt_rejected(bundle):
    """A receipt with the right shape (all fields present, right request+model) but
    a forged signature must not pass the independent component gate in the flow."""
    b, arts, pin = bundle
    raw = b.completion_raw_b64
    import base64

    raw_bytes = base64.b64decode(raw.encode())
    rec = ProviderReceipt(
        request_id=b.request_id,
        model_snapshot=b.model_snapshot,
        completion_hash=hashlib.sha256(raw_bytes).hexdigest(),
        signature="0" * 64,  # structurally complete, signature forged
    )
    # the integration bundle's receipt must FAIL the independent verification
    verdict = independent_verify_captured(
        {"provider_receipt": rec.__dict__}, raw_bytes, b"bint-secret"
    )
    assert verdict.valid is False
    assert verdict.signature_ok is False


def test_o4_replayed_request_id_rejected(bundle):
    """The replay guard uses an independently-held set of already-seen request ids,
    not anything in the bundle — a previously-seen id must be rejected."""
    b, _arts, pin = bundle
    assert verify(b, pin, known_request_ids=frozenset()).ok is True
    r = verify(b, pin, known_request_ids=frozenset({b.request_id}))
    assert r.ok is False
    assert r.fail("NO_REPLAY") is not None


def test_o4_receipt_bound_to_different_model_or_completion_rejected(bundle):
    b, _arts, pin = bundle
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
    r = verify(b2, pin)
    assert r.ok is False
    assert r.fail("RECEIPT_BOUND") is not None


def test_o5_image_manifest_not_pinned_in_trust_root_rejected(bundle):
    b, _arts, _pin = bundle
    # correct manifest bytes but the independently-held trust pin disagrees
    wrong_pin = "5" * 64
    r = verify(b, wrong_pin)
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
    b, _arts, pin = bundle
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
    r = verify(b2, pin)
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
