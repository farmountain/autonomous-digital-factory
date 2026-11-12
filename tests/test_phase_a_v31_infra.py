"""S13-R3 v3.1 Phase A: external-infrastructure slice gating tests (offline).

Exercises the seven normative IMPLEMENTATION ACCEPTANCE CRITERIA fail-closed:
C1 hostile witness matrix; C2 per-attempt witnessed PENDING; C3 A10 receipt rejection
of fabricated-consistent stores; C4 content-addressed hash/exec closure; C5
selective-abort-inside-threshold invalidation; C6 two-key trust-root enforcement;
C7 evidence produced as real test output (this file).
"""

import hashlib

import pytest

from adf.governance.bias_monitor import INCONCLUSIVE, ValidityMonitor
from adf.governance.claims_gate import ClaimsGate
from adf.governance.provider_receipt import bindings_match, issue, verify
from adf.governance.runtime_image import ContentImage
from adf.governance.trust_root import TrustRoot
from adf.governance.witness_gate import GuardedInvocation, WitnessLog
from adf.governance.witness_server import WitnessClient, WitnessServer


# --- C1 hostile witness matrix: force/rewrite denied + shortfall --------------
def test_witness_rewrite_is_denied_and_shortfall_detected():
    server = WitnessServer()

    assert server.try_rewrite(0, "forged") is False  # denyNonFastForwards
    assert server.shortfall(5) is True  # not enough published entries
    server.publish("PENDING", "u:1:n")
    server.publish("TAIL", "abc")
    assert server.shortfall(2) is False  # declared count reached


def test_client_is_publish_only():
    server = WitnessServer()
    client = WitnessClient(server)
    rec = client.publish_pending("u1", 1, "n1")
    assert server.witnessed(rec)
    # client has no rewrite/force path
    assert not hasattr(client, "rewrite")
    assert not hasattr(client, "force_publish")


# --- C2 per-attempt witnessed PENDING before every call incl. retries ---------
def test_per_attempt_pending_published_for_retries():
    calls = []

    def planner(unit, attempt, nonce):
        calls.append(attempt)
        return attempt

    gate = GuardedInvocation(planner, WitnessLog())
    gate.invoke("u1")
    gate.invoke("u1")
    gate.invoke("u1")

    assert calls == [1, 2, 3]  # every attempt reached the planner
    pending = gate._witness._entries
    assert len([e for e in pending if e["unit"] == "u1"]) == 3  # distinct per attempt


def test_withheld_pending_is_shortfall_for_trust_schedule():
    server = WitnessServer()
    server.publish("PENDING", "u1:1:n")
    assert server.shortfall(4) is True  # trust root declared 4 units


# --- C3 A10 receipt: fabricated-consistent store has no valid receipt ---------
def test_tampered_or_absent_receipt_rejected():
    secret = b"kfs1-test-secret"
    raw = b"PLAN task A"
    rec = issue("r1", "snap-1", raw, secret)

    assert verify(rec, secret) is True
    assert bindings_match(rec, raw, "r1") is True
    assert verify(rec, b"wrong-secret") is False  # bad signature
    assert bindings_match(rec, b"different", "r1") is False  # bad binding


def test_confirmatory_claim_blocked_without_valid_receipt():
    g = ClaimsGate()
    v = g.authorize(
        claim_type="descriptive_counts",
        axis="planner_quality",
        numerator=2,
        denominator=3,
        evidence_class="LIVE",
        provider_receipt=False,
        monitor_blocks=False,
    )
    assert v.allowed is False


# --- C4 content-addressed image: hash/exec closure ----------------------------
def test_module_tamper_refuses_load(tmp_path):
    mod = tmp_path / "mod.py"
    good = b"x=1\n"
    mod.write_bytes(good)
    image = ContentImage({"mod.py": hashlib.sha256(good).hexdigest()})

    assert image.load(tmp_path, "mod.py") == good
    mod.write_bytes(b"x=2\n")  # tamper after manifest
    with pytest.raises(RuntimeError):
        image.load(tmp_path, "mod.py")


def test_unpinned_image_manifest_rejected():
    good = b"x=1\n"
    image = ContentImage({"mod.py": hashlib.sha256(good).hexdigest()})
    assert (
        image.image_manifest_is_pinned(hashlib.sha256(b"mod.py=digest").hexdigest())
        is False
    )  # manifest not bound to the trust-root pin


# --- C5 selective-abort inside thresholds still invalidates --------------------
def test_proxy_cluster_blocks_confirmatory():
    m = ValidityMonitor()
    for i, v in enumerate(
        ["VALID", "VALID", "INCONCLUSIVE", "INCONCLUSIVE", "INCONCLUSIVE"]
    ):
        m.update(f"a{i}", "baseline", v)
    assert m.blocks_confirmatory()


def test_validity_monitor_blocks_when_threshold_exceeded():
    m = ValidityMonitor()
    for i in range(20):
        m.update(f"u{i}", "armA", INCONCLUSIVE)
    assert m.blocks_confirmatory()


# --- C6 two-key trust-root enforcement ---------------------------------------
def test_single_credential_change_rejected():
    tr = TrustRoot()
    with pytest.raises(PermissionError):
        tr.request_change({"m": "h"}, ["keyA"])
    assert tr.single_credential_change_is_rejected({"m": "h"}, "keyA") is True


def test_two_distinct_keys_required_not_zero_or_duplicate():
    tr = TrustRoot()
    with pytest.raises(PermissionError):
        tr.request_change({"m": "h"}, [])  # zero keys
    with pytest.raises(PermissionError):
        tr.request_change({"m": "h"}, ["keyA", "keyA"])  # duplicate is one distinct key
    tr.request_change({"m": "h"}, ["keyA", "keyB"])  # two distinct -> accepted
    assert tr.pinned == {"m": "h"}
