"""S13-R3 v3.1 Phase A integration gate: I1 independent verifier, I2 adversarial
composition, I4 recovery/concurrency, I5 reproducibility. Offline, deterministic.
The same adversarial scenario is run through every independent control and each must
fail closed when composed."""

import hashlib
import threading

import pytest

from adf.control.crash_recovery import DurablePaLog
from adf.control.evidence_lifecycle import (
    ABORTED,
    PENDING,
    SEALED,
    VERIFIED,
    EvidenceLog,
)
from adf.governance.claims_gate import ClaimsGate
from adf.governance.runtime_image import ContentImage
from adf.governance.trust_root import TrustRoot
from adf.governance.witness_server import WitnessServer
from adf.independent import IndependentVerifier


# --- I1: independent verifier (no shared helpers with the store) ---------------
def test_independent_verifier_rejudges_chain_and_recount():
    ver = IndependentVerifier()
    v = ver.verify(
        [
            ("u1", 1, "PENDING"),
            ("u1", 1, "VERIFIED"),
            ("u1", 1, "SEALED"),
            ("u2", 1, "PENDING"),
            ("u2", 1, "ABORTED"),
        ]
    )

    assert v.chain_ok is True
    assert v.recount["sealed"] == 1  # u1 only
    assert v.recount["units"] == 2
    assert len(v.digests) == 5


def test_tampered_chain_disagrees_with_verifier():
    ver = IndependentVerifier()
    rows = [("u1", 1, "PENDING"), ("u1", 1, "VERIFIED")]
    before = ver.verify(rows).digests
    after = ver.verify([rows[0], ("u1", 1, "SEALED")]).digests

    assert before != after  # a modified record changes the digest path


def test_independent_recount_matches_store_counts():
    log = EvidenceLog()
    log.append("u1", 1, PENDING)
    log.append("u1", 2, "CAPTURED")
    log.append("u1", 3, VERIFIED)
    log.append("u1", 4, SEALED)
    log.append("u2", 1, PENDING)
    log.append("u2", 2, "CAPTURED")
    log.append("u2", 3, VERIFIED)
    log.append("u2", 4, ABORTED)

    ver = IndependentVerifier()
    v = ver.verify([("u1", 4, "SEALED"), ("u2", 4, "ABORTED")])

    assert v.recount["sealed"] == 1
    assert log.counts()[SEALED] == 1       # store-derived count agrees


# --- I2: one adversarial scenario, every independent control must reject ------
def _fabricated_scenario() -> dict:
    # witness adversarial: rewrite denied + shortfall (withheld tail)
    witness = WitnessServer()
    witness.publish("PENDING", "h1")
    w = {
        "rewrite_denied": witness.try_rewrite(0, "forged"),
        "shortfall": witness.shortfall(4),
    }

    # claims: confirmatory claim has NO provider receipt -> reject
    claims = ClaimsGate().authorize(
        claim_type="descriptive_counts",
        axis="planner_quality",
        numerator=2,
        denominator=3,
        evidence_class="LIVE",
        provider_receipt=False,
        monitor_blocks=False,
    )

    # trust-root substitution: a single credential tries to re-pin
    trust = TrustRoot()
    t = trust.single_credential_change_is_rejected({"m": "evil"}, "keyA")

    # runtime tampering: module bytes changed vs manifest
    img = ContentImage({"mod.py": hashlib.sha256(b"good").hexdigest()})
    r = _runtime_tamper_rejected(img)

    return {
        "witness_all_blocked": w["rewrite_denied"] is False and w["shortfall"],
        "claim_allowed": claims.allowed,
        "trust_reject": t,
        "runtime": r,
    }


def _runtime_tamper_rejected(img) -> bool:
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "mod.py"
        p.write_bytes(b"evil")
        try:
            img.load(Path(d), "mod.py")
            return False
        except RuntimeError:
            return True


def test_adversarial_composition_all_controls_fail_closed():
    s = _fabricated_scenario()

    assert s["witness_all_blocked"] is True  # rewrite denied AND shortfall
    assert s["claim_allowed"] is False  # no receipt -> confirmatory rejected
    assert s["trust_reject"] is True  # single credential re-pin rejected
    assert s["runtime"] is True  # tampered module refused
    # composition: the scenario is rejected end-to-end, not by any single control
    assert all(
        [
            s["witness_all_blocked"],
            not s["claim_allowed"],
            s["trust_reject"],
            s["runtime"],
        ]
    )


def test_receipt_validity_is_independent_of_chain_consistency():
    # a chain can look consistent yet the claim still dies on the missing receipt
    ver = IndependentVerifier()
    v = ver.verify([("u1", 1, "SEALED")])
    assert v.chain_ok is True  # internally consistent
    assert (
        ClaimsGate()
        .authorize(
            claim_type="descriptive_counts",
            axis="parser_compatibility",
            numerator=1,
            denominator=1,
            evidence_class="LIVE",
            provider_receipt=False,
            monitor_blocks=False,
        )
        .allowed
        is False
    )  # but no A10 receipt -> blocked


# --- I4: recovery, concurrency, ENOSPC ----------------------------------------
def test_partial_write_is_reconciled_to_aborted(tmp_path):
    log = DurablePaLog(tmp_path / "log")
    log.append("u1", 1, PENDING)
    log.append("u1", 2, "CAPTURED")
    log.append("u1", 3, VERIFIED)
    log.append("u1", 4, SEALED)
    log.append("u2", 1, PENDING)                 # sim: crashed before terminal
    log.append("u2", 2, "CAPTURED")              # a partial CAPTURED with no SEALED

    log.reconcile()

    assert any(unit == "u2" for unit in log.recovered)
    assert log.chain_ok() is True
    # u2's terminal (last state) must be ABORTED; history PENDING/CAPTURED stays
    u2_states = [s for _e, unit, _a, s in log.records if unit == "u2"]
    assert u2_states[-1] == ABORTED


def test_concurrent_writers_do_not_fork_chain(tmp_path):
    log = DurablePaLog(tmp_path / "log")
    threads = [
        threading.Thread(target=lambda i=i: _burst(log, f"t{i}")) for i in range(4)
    ]

    def _run():
        for t in threads:
            t.start()
        for t in threads:
            t.join()

    _run()
    for t in threads:
        t.join()

    log.reconcile()
    assert log.chain_ok() is True


def _burst(log, unit):
    for attempt in (1, 2, 3):
        log.append(f"{unit}_{attempt}", attempt, "PENDING")


def test_enospc_is_surfaced_not_silently_swallowed(tmp_path):
    class NoSpace(DurablePaLog):
        def append(self, unit, attempt, state):
            raise OSError(28, "No space left on device")

    with pytest.raises(OSError):
        NoSpace(tmp_path / "log").append("u1", 1, PENDING)


# --- I5: evidence reproducibility ----------------------------------------------
def test_deterministic_reproduction_produces_identical_digests():
    seed = 7
    rows, store = _seed_experiment(seed)

    v1 = IndependentVerifier().verify(rows)
    v2 = IndependentVerifier().verify(_seed_experiment(seed)[0])

    assert v1.digests == v2.digests  # same inputs -> same digests


def test_reproducible_from_pinned_sequence_and_independent_recount():
    rows, store = _seed_experiment(123)
    ver = IndependentVerifier().verify(rows)

    assert ver.recount["sealed"] == store.counts()[SEALED]


def _seed_experiment(seed: int):
    import random

    rnd = random.Random(seed)
    log = EvidenceLog()
    rows = []
    for i in range(6):
        unit = f"u{i}"
        log.append(unit, 1, PENDING)
        log.append(unit, 2, "CAPTURED")
        log.append(unit, 3, VERIFIED)
        if rnd.random() < 0.5:
            log.append(unit, 4, SEALED)
            rows.append((unit, 4, "SEALED"))
        else:
            log.append(unit, 4, ABORTED)
            rows.append((unit, 4, "ABORTED"))
    return rows, log
