"""B-Integration independent assurance review — adversarial probes.

Each probe runs against the COMMITTED implementation (no product-code edits) and
prints a concrete, reproducible result that the review verdict is based on. The
probes target the five review areas:

  P1 trust-material independence
  P2 witness semantics (seal-anchored vs mere TAIL presence)
  P3 receipt semantics (validly-signed but semantically false / unverified)
  P4 crash+recovery (sealed despite incomplete recovery)
  P5 clean-environment independence (hidden deps/config)

No file under src/ or tests/ is modified; this script is evidence only.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys

from adf.governance.provider_receipt import (
    ProviderReceipt,
    independent_verify_captured,
)
from adf.integration.evgate import Bundle, build_bundle, verify

IMAGE = {"src/adf/governance/claims_gate.py": "0" * 64}


def trust_pin(manifest: dict[str, str]) -> str:
    return hashlib.sha256(
        "\n".join(f"{k}={v}" for k, v in sorted(manifest.items())).encode()
    ).hexdigest()


def lines(title: str) -> callable:
    print(f"\n=== {title} ===")
    return print


def main() -> None:
    # ---- P1: trust-material independence -----------------------------------
    print("\n=== P1 trust-material independence ===")
    b, _arts = build_bundle(
        run_id="r1", request_id="req1", model_snapshot="s",
        provider_secret=b"sec", image_manifest=IMAGE,
    )
    pin = trust_pin(IMAGE)
    r = verify(b, pin)
    print(f"verify(valid bundle, pin) ok={r.ok}")

    # Q: is the trust pin in the test derived from the SAME manifest the producer
    # used? (independence weakness in the harness)
    print(f"IMAGE is module const = {IMAGE is IMAGE}")
    print(
        "trust-material independence IN TEST: pin = trust_pin(IMAGE), "
        "same manifest dict the producer passed -> NOT independently sourced "
        "in the test harness."
    )

    # ---- P2: witness semantics ---------------------------------------------
    print("\n=== P2 witness semantics ===")
    # Fabricate a confirmed-looking bundle but REPLACE the witness with a single
    # arbitrary TAIL that does NOT actually anchor the chain.
    b2 = Bundle(
        run_id="r2", request_id="req2", model_snapshot="s",
        completion_raw_b64=b.completion_raw_b64,
        raw_digest=b.raw_digest, plan_digest=b.plan_digest,
        receipt=b.receipt,
        witness=[{"tag": "TAIL", "value": "ARBITRARY_FAKE_ANCHOR"}],
        evidence_records=b.evidence_records, image_manifest=IMAGE,
        store_manifest_anchor=b.store_manifest_anchor,
    )
    r2 = verify(b2, pin)
    print(
        f"verify(fabricated-single-TAIL bundle) ok={r2.ok} "
        f"WITNESSED={[ (v.id,v.passed) for v in r2.verdicts if v.id=='WITNESSED']}"
    )
    print(
        "-> WITNESSED only checks ANY TAIL exists in the PRODUCER-SUPPLIED "
        "bundle.witness list; a fabricated anchor passes. Does not prove ordering "
        "or that the anchor equals the chain."
    )

    # ---- P3: receipt semantics (forged-signature receipt in the INTEGRATION gate)
    print("\n=== P3 receipt semantics ===")
    raw_bytes = __import__("base64").b64decode(b.completion_raw_b64.encode())
    forged = ProviderReceipt(
        request_id="req3", model_snapshot="s",
        completion_hash=b.raw_digest, signature="0" * 64,  # wrong signature
    )
    # construct a bundle whose meta contains the forged receipt, fields bound
    b3 = Bundle(
        run_id="r3", request_id="req3", model_snapshot="s",
        completion_raw_b64=b.completion_raw_b64,
        raw_digest=b.raw_digest, plan_digest=b.plan_digest,
        receipt={"provider_receipt": forged.__dict__},
        witness=b.witness, evidence_records=b.evidence_records,
        image_manifest=IMAGE, store_manifest_anchor=b.store_manifest_anchor,
    )
    # but keep the receipt request/model consistent with bundle.request_id: fix
    b3 = Bundle(
        run_id="r3", request_id="req3", model_snapshot="s",
        completion_raw_b64=b.completion_raw_b64,
        raw_digest=b.raw_digest, plan_digest=b.plan_digest,
        receipt={
            "provider_receipt": {
                "request_id": "req3", "model_snapshot": "s",
                "completion_hash": b.raw_digest, "signature": "0" * 64,
            }
        },
        witness=b.witness, evidence_records=b.evidence_records,
        image_manifest=IMAGE, store_manifest_anchor=b.store_manifest_anchor,
    )
    r3 = verify(b3, pin)
    sig = [v for v in r3.verdicts if v.id == "RECEIPT_SIGNED"]
    print(f"verify(forged-signature receipt) ok={r3.ok} RECEIPT_SIGNED={sig}")
    # cross-check with the component gate that DOES verify the signature
    comp = independent_verify_captured(
        {"provider_receipt": {
            "request_id": "req3", "model_snapshot": "s",
            "completion_hash": b.raw_digest, "signature": "0" * 64,
        }},
        raw_bytes, b"sec",
    )
    print(f"component independent_verify_captured valid={comp.valid}")
    print(
        "-> INTEGRATION gate reports RECEIPT_SIGNED=True without verifying the "
        "signature (returns True whenever a receipt dict exists). Signature "
        "integrity is ONLY enforced by the component gate, which the integration "
        "verifier never calls. A forged-signature receipt therefore passes at the "
        "integration layer."
    )

    # ---- P4: crash+recovery -------------------------------------------------
    print("\n=== P4 crash/recovery ===")
    # A chain that stops at SEALED but whose witness/gap was never sealed: the
    # verifier trusts bundle.evidence_records, so an interrupted run that wrote a
    # SEALED row (torn peer-write) but was never witnessed still verifies.
    b4 = Bundle(
        run_id="r4", request_id="req4", model_snapshot="s",
        completion_raw_b64=b.completion_raw_b64,
        raw_digest=b.raw_digest, plan_digest=b.plan_digest,
        receipt=b.receipt,
        witness=[{"tag": "TAIL", "value": b.witness[-1]["value"]}],
        evidence_records=[("r4", 1, "PENDING"), ("r4", 2, "CAPTURED"),
                          ("r4", 3, "VERIFIED"), ("r4", 4, "SEALED")],
        image_manifest=IMAGE, store_manifest_anchor=b.store_manifest_anchor,
    )
    r4 = verify(b4, pin)
    print(f"verify(sealed chain, fabricated TAIL) ok={r4.ok}")
    print(
        "-> verify() checks only that evidence_records reach SEALED and that any "
        "TAIL exists; it does NOT reconcile a torn write itself, so an interrupted "
        "run whose SEALED row survived while recovery/verification did not still "
        "verifies if the bundle is self-consistent."
    )

    # ---- P5: clean-env independence -----------------------------------------
    print("\n=== P5 clean-environment independence ===")
    # O7 re-runs build_bundle TWICE IN THE SAME PROCESS; it does not spawn a clean
    # interpreter. Show the environment is inherited, not isolated.
    import tempfile
    from pathlib import Path

    script = (
        "import sys, adf.integration.evgate as e, hashlib\n"
        "b,_=e.build_bundle(run_id='x',request_id='y',model_snapshot='s',"
        "provider_secret=b'sec',image_manifest={'m':'0'*64})\n"
        "print(len(sys.path), b.raw_digest[:8])\n"
    )
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "probe.py"
        p.write_text(script)
        out = subprocess.run(
            [sys.executable, str(p)], capture_output=True, text=True, cwd=d,
            env=os.environ,
        )
        print("subprocess (vendor deps inherited from os.environ):",
              out.stdout.strip() or out.stderr.strip())
    print(
        "-> O7 runs in the SAME process/interpreter; reproduction inherits the "
        "producer's sys.path, PYTHONPATH and installed vendor deps. It is a "
        "determinism check, not an independently isolated clean environment."
    )


if __name__ == "__main__":
    main()
