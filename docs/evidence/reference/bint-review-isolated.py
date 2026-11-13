"""Isolated adversarial probes — only ONE variable differs from a valid bundle.

Every bundle below uses run_id == unit-id == request_id consistently so that the
only thing changing is the exact attack vector. This makes each find unambiguous.
"""
import base64
import hashlib

from adf.governance.provider_receipt import independent_verify_captured
from adf.integration.evgate import Bundle, build_bundle, verify

IMAGE = {"src/adf/governance/claims_gate.py": "0" * 64}
pin = hashlib.sha256(
    "\n".join(f"{k}={v}" for k, v in sorted(IMAGE.items())).encode()
).hexdigest()

# A valid reference bundle (run/unit/request all "auth-run")
ref, _ = build_bundle(
    run_id="auth-run", request_id="auth-run", model_snapshot="sm",
    provider_secret=b"sec", image_manifest=IMAGE,
)
raw = base64.b64decode(ref.completion_raw_b64.encode())

def valid_bundle(run_id="auth-run", model="sm", witness=None, receipt=None):
    return Bundle(
        run_id=run_id, request_id=run_id, model_snapshot=model,
        completion_raw_b64=ref.completion_raw_b64,
        raw_digest=ref.raw_digest, plan_digest=ref.plan_digest,
        receipt=receipt if receipt is not None else ref.receipt,
        witness=witness if witness is not None else ref.witness,
        evidence_records=[(run_id, 1, "PENDING"), (run_id, 2, "CAPTURED"),
                          (run_id, 3, "VERIFIED"), (run_id, 4, "SEALED")],
        image_manifest=IMAGE, store_manifest_anchor=ref.store_manifest_anchor,
    )

def dump(label, bb):
    r = verify(bb, pin)
    print(label, "-> ok=", r.ok)
    for v in r.verdicts:
        print("    ", v.id, v.passed, "|", v.detail[:70])

print("REFERENCE (valid):")
dump(" valid", ref)
print("REFERENCE via valid_bundle helper:")
dump(" rebuilt", valid_bundle())

# P2: identical valid bundle but the witness TAIL is an arbitrary fake anchor
fake_witness = list(ref.witness)
fake_witness[-1] = {"tag": "TAIL", "value": "ARBITRARY_FALSE_ANCHOR"}
dump("P2 witness=fabricated TAIL (looks witnessed)", valid_bundle(witness=fake_witness))

# P2b: the final lifecycle record says SEALED but NO witness was ever published
dump("P2b witness=[] (sealed, never witnessed)", valid_bundle(witness=[]))

# P3: forged signature, everything else bound correctly
forged_receipt = {"provider_receipt": {
    "request_id": "auth-run", "model_snapshot": "sm",
    "completion_hash": ref.raw_digest, "signature": "0" * 64,
}}
dump("P3 forged-signature receipt", valid_bundle(receipt=forged_receipt))

# component cross-check for P3
comp = independent_verify_captured(forged_receipt, raw, b"sec")
print("   [component independent_verify_captured valid=%s]" % comp.valid)
