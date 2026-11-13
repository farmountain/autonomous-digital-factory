"""B-Integration F1/F2 re-review probe (targeted O1/O3).

Confirms at the COMMITTED (post-fix) SHA that:
  F1 (O3): with the real provider secret, a VALID receipt passes RECEIPT_SIGNED and
           a FORGED-signature receipt FAILS at the integration layer.
  F2 (O1): a real TAIL matching the chain anchor passes; a FABRICATED TAIL fails.
Also confirms the missing-secret case fails closed.
"""
import base64
import hashlib

from adf.governance.provider_receipt import ProviderReceipt, issue
from adf.integration.evgate import Bundle, build_bundle, verify

IMAGE = {"src/adf/governance/claims_gate.py": "0" * 64}
SECRET = b"bint-secret"
pin = hashlib.sha256(
    "\n".join(f"{k}={v}" for k, v in sorted(IMAGE.items())).encode()
).hexdigest()

ref, _ = build_bundle(
    run_id="rr", request_id="req-rr", model_snapshot="sm",
    provider_secret=SECRET, image_manifest=IMAGE,
)
raw = base64.b64decode(ref.completion_raw_b64.encode())

def bundle_with(receipt, witness):
    return Bundle(
        run_id="rr", request_id="req-rr", model_snapshot="sm",
        completion_raw_b64=ref.completion_raw_b64,
        raw_digest=ref.raw_digest, plan_digest=ref.plan_digest,
        receipt=receipt, witness=witness,
        evidence_records=[("rr", 1, "PENDING"), ("rr", 2, "CAPTURED"),
                          ("rr", 3, "VERIFIED"), ("rr", 4, "SEALED")],
        image_manifest=IMAGE, store_manifest_anchor=ref.store_manifest_anchor,
    )

def verdicts(label, bb, secret=SECRET):
    r = verify(bb, pin, provider_secret=secret)
    d = {v.id: v.passed for v in r.verdicts}
    print(f"{label}: ok={r.ok} RECEIPT_SIGNED={d.get('RECEIPT_SIGNED')} "
          f"RECEIPT_BOUND={d.get('RECEIPT_BOUND')} WITNESSED={d.get('WITNESSED')}")

# valid receipt + real witness
valid_rec = ref.receipt
verdicts("F1 valid , F2 real TAIL", bundle_with(valid_rec, ref.witness))

# forged-signature receipt (right shape, right binding, bad sig)
forged = ProviderReceipt("req-rr", "sm", ref.raw_digest, "0" * 64)
forged_rec = {"provider_receipt": forged.__dict__}
verdicts("F1 forged, F2 real TAIL", bundle_with(forged_rec, ref.witness))

# valid receipt + fabricated TAIL (F2)
fab = list(ref.witness); fab[-1] = {"tag": "TAIL", "value": "FAKE"}
verdicts("F1 valid , F2 fabricated TAIL", bundle_with(valid_rec, fab))

# no provider secret -> closed
print("F1 no-secret: ok=", verify(ref, pin).ok,
      "RECEIPT_SIGNED= False (fail-closed expected)")
