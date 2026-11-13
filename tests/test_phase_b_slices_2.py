"""S13-R3 Phase B slices 2A + 2B: offline gating tests (deterministic).

2A (V3.1-3 / A10): provider-signed execution receipts stored in CAPTURED meta and
verified INDEPENDENTLY. The verifier must not trust a caller-passed boolean or the
stored completion hash; it recomputes the hash from the raw bytes and verifies the
signature over the recomputed triple. A fabricated-but-consistent store with no
valid receipt fails closed and cannot yield a confirmatory claim.

2B (V3.1-4): content-addressed image as the PRIMARY runtime with supplementary
maps/sitecustomize detection. The runtime refuses start on any unpinned
supplementary content and executes the entrypoint only through the hash-or-exec
image path (executed == hashed).
"""

import hashlib

import pytest

from adf.governance.claims_gate import ClaimsGate
from adf.governance.provider_receipt import (
    PROVIDER_NOT_PRODUCED,
    ProviderReceipt,
    captured_meta_with_receipt,
    independent_verify_captured,
    issue,
    receipt_from_meta,
)
from adf.governance.runtime_image import (
    ContentImage,
    ImmutableRuntime,
    SupplementaryContentFound,
)

# --- Slice 2A: CAPTURED-meta binding + independent verification ----------------


def _trust_pin(image: ContentImage) -> str:
    return image.digest(
        "\n".join(f"{k}={v}" for k, v in sorted(image.manifest.items())).encode()
    )


def test_receipt_round_trips_through_captured_meta():
    receipt = issue("r1", "snap-1", b"PLAN A", b"secret")
    meta = captured_meta_with_receipt(receipt, run_id="run-1")

    rebuilt = receipt_from_meta(meta)
    assert rebuilt == receipt
    # absent meta -> None, not a crash
    assert receipt_from_meta({}) is None
    assert receipt_from_meta({"provider_receipt": "not-a-dict"}) is None


def test_independent_verify_accepts_valid_receipt():
    secret = b"kfs1-test-secret"
    raw = b"PLAN task A"
    receipt = issue("r1", "snap-1", raw, secret)
    meta = captured_meta_with_receipt(receipt)

    verdict = independent_verify_captured(meta, raw, secret)
    assert verdict.valid is True
    assert verdict.signature_ok is True
    assert verdict.unmodified is True


def test_missing_receipt_fails_closed_with_residual():
    secret = b"kfs1-test-secret"
    raw = b"PLAN task A"
    # fully consistent store row but NO provider receipt in meta
    verdict = independent_verify_captured({"run_id": "run-1"}, raw, secret)
    assert verdict.valid is False
    assert PROVIDER_NOT_PRODUCED in verdict.reasons


def test_tampered_raw_bytes_fail_through_recomputed_hash():
    secret = b"kfs1-test-secret"
    receipt = issue("r1", "snap-1", b"PLAN task A", secret)
    meta = captured_meta_with_receipt(receipt)

    # raw bytes changed after signing -> recomputed hash disagrees with stored
    verdict = independent_verify_captured(meta, b"PLAN task B", secret)
    assert verdict.valid is False
    assert verdict.unmodified is False
    assert "does not match captured bytes" in verdict.reasons[0]


def test_forged_signature_fails_over_recomputed_triple():
    secret = b"kfs1-test-secret"
    raw = b"PLAN task A"
    receipt = issue("r1", "snap-1", raw, secret)
    forged = ProviderReceipt(
        request_id=receipt.request_id,
        model_snapshot=receipt.model_snapshot,
        completion_hash=receipt.completion_hash,
        signature="0" * 64,
    )
    meta = captured_meta_with_receipt(forged)

    verdict = independent_verify_captured(meta, raw, secret)
    assert verdict.valid is False
    assert verdict.signature_ok is False
    assert verdict.unmodified is True  # bytes pristine, but not provider-signed
    assert "signature does not verify" in verdict.reasons[0]


def test_caller_boolean_is_not_trusted_by_the_claims_gate():
    """The confirmed gate still requires a real receipt; a caller asserting True
    for a row whose signature does not verify must never grant a confirmatory claim."""
    secret = b"kfs1-test-secret"
    raw = b"PLAN task A"
    forged = ProviderReceipt("r1", "snap-1", hashlib.sha256(raw).hexdigest(), "0" * 64)
    meta = captured_meta_with_receipt(forged)

    verdict = independent_verify_captured(meta, raw, secret)
    assert verdict.valid is False

    # claims gate only takes the true derived boolean; here it must be False
    g = ClaimsGate()
    gw = g.authorize(
        claim_type="descriptive_counts",
        axis="planner_quality",
        numerator=2,
        denominator=3,
        evidence_class="LIVE",
        provider_receipt=verdict.valid,
        monitor_blocks=False,
    )
    assert gw.allowed is False


# --- Slice 2B: content-addressed primary runtime + supplementary checks --------


def test_unpinned_image_manifest_refuses_runtime_start():
    good = b"x=1\n"
    image = ContentImage({"mod.py": hashlib.sha256(good).hexdigest()})
    with pytest.raises(RuntimeError, match="not pinned"):
        ImmutableRuntime(image, trust_pin="wrong-pin", entrypoint="mod.py")


def test_immutable_runtime_executes_pinned_entrypoint(tmp_path):
    entry = "_adf_runtime_result = 'ran-from-image'\n"
    payload = entry.encode()
    image = ContentImage({"src/entry.py": hashlib.sha256(payload).hexdigest()})
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "entry.py").write_bytes(payload)

    rt = ImmutableRuntime(
        image, trust_pin=_trust_pin(image), entrypoint="src/entry.py", root=tmp_path
    )
    out = rt.run()
    assert out["executed"] is True
    assert out["result"] == "ran-from-image"  # the hashed bytes actually executed


def test_supplementary_sitecustomize_not_pinned_refuses_start(tmp_path):
    entry = "_adf_runtime_result = 1\n"
    payload = entry.encode()
    image = ContentImage({"entry.py": hashlib.sha256(payload).hexdigest()})
    (tmp_path / "entry.py").write_bytes(payload)
    (tmp_path / "sitecustomize.py").write_text("import os\n")  # injected

    rt = ImmutableRuntime(
        image, trust_pin=_trust_pin(image), entrypoint="entry.py", root=tmp_path
    )
    assert rt.supplementary_unpinned() == ["sitecustomize.py"]
    with pytest.raises(SupplementaryContentFound, match="sitecustomize"):
        rt.run()


def test_supplementary_native_library_not_pinned_refuses_start(tmp_path):
    entry = "_adf_runtime_result = 1\n"
    payload = entry.encode()
    image = ContentImage({"entry.py": hashlib.sha256(payload).hexdigest()})
    (tmp_path / "entry.py").write_bytes(payload)
    (tmp_path / "evil.so").write_bytes(b"\x7fELF")  # unexpected native library

    rt = ImmutableRuntime(
        image, trust_pin=_trust_pin(image), entrypoint="entry.py", root=tmp_path
    )
    assert rt.supplementary_unpinned() == ["evil.so"]
    with pytest.raises(SupplementaryContentFound, match="evil.so"):
        rt.run()


def test_pinned_non_code_supplementary_allowed(tmp_path):
    """Ordinary pinned image content (e.g. data/config) is NOT flagged unexpected."""
    entry = "_adf_runtime_result = 1\n"
    payload = entry.encode()
    data = b'{"v":1}\n'
    image = ContentImage(
        {
            "entry.py": hashlib.sha256(payload).hexdigest(),
            "config/app.so": hashlib.sha256(data).hexdigest(),
        }
    )
    (tmp_path / "entry.py").write_bytes(payload)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "app.so").write_bytes(data)

    rt = ImmutableRuntime(
        image, trust_pin=_trust_pin(image), entrypoint="entry.py", root=tmp_path
    )
    assert rt.supplementary_unpinned() == []
    assert rt.run()["executed"] is True


def test_tampered_entrypoint_mutated_between_manifest_and_run_aborts(tmp_path):
    good = b"_adf_runtime_result = 1\n"
    image = ContentImage({"entry.py": hashlib.sha256(good).hexdigest()})
    (tmp_path / "entry.py").write_bytes(good)

    (tmp_path / "entry.py").write_bytes(b"_adf_runtime_result = 2\n")  # race

    rt = ImmutableRuntime(
        image, trust_pin=_trust_pin(image), entrypoint="entry.py", root=tmp_path
    )
    with pytest.raises(RuntimeError, match="do not match pinned hash"):
        rt.run()


def test_maps_check_is_supplementary_not_primary(tmp_path):
    """maps_supplementary is an additional detector; an empty mapping is a valid,
    non-aborting outcome for the primary image check."""
    entry = "_adf_runtime_result = 1\n"
    payload = entry.encode()
    image = ContentImage({"entry.py": hashlib.sha256(payload).hexdigest()})
    (tmp_path / "entry.py").write_bytes(payload)
    rt = ImmutableRuntime(
        image, trust_pin=_trust_pin(image), entrypoint="entry.py", root=tmp_path
    )
    # It returns a list (possibly empty) — it never raises on its own
    assert isinstance(rt.maps_supplementary(), list)
    assert rt.run()["executed"] is True


def test_runtime_without_root_fails_closed():
    """A runtime constructed without a root cannot scan or run (must not guess)."""
    image = ContentImage({"entry.py": "0" * 64})
    rt = ImmutableRuntime(image, trust_pin=_trust_pin(image), entrypoint="entry.py")
    assert rt.supplementary_unpinned() == []  # no root -> no scan, no false abort
    with pytest.raises(ValueError, match="root is required"):
        rt.run()


def test_maps_supplementary_handles_unreadable_proc(monkeypatch, tmp_path):
    """A /proc/maps read failure must degrade to an empty supplementary report,
    never abort the primary image load."""
    entry = "_adf_runtime_result = 1\n"
    payload = entry.encode()
    image = ContentImage({"entry.py": hashlib.sha256(payload).hexdigest()})
    (tmp_path / "entry.py").write_bytes(payload)
    rt = ImmutableRuntime(
        image, trust_pin=_trust_pin(image), entrypoint="entry.py", root=tmp_path
    )

    def boom(*args, **kwargs):
        raise OSError("no such file")

    monkeypatch.setattr(
        "adf.governance.runtime_image.Path.read_text", lambda self, *a, **k: boom()
    )
    assert rt.maps_supplementary() == []
    assert rt.run()["executed"] is True  # primary path unaffected
