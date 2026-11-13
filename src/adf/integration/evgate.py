"""S13-R3 Phase B — Integration Assurance Gate (offline, synthetic).

B-Integration composes the Phase B components into one real, persisted evidence
chain and then RE-EXAMINES it from the raw stores alone — no producer PASS
summary is ever handed to the verifier.

Two layers, deliberately separated so the verdict is independent:

- `build_bundle(...)` drives a synthetic execution through the real persisted
  components (HardenedRawStore for raw output, real HTTP witness, provider-signed
  receipt bound to CAPTURED meta, lifecycle SEAL, content-addressed image manifest)
  and returns a serializable `Bundle` of RAW facts only.

- `verify(bundle, expected_trust_pin)` reconstructs every verdict from the raw
  bundle plus an independently-held trust pin. It computes nothing by trusting
  the runner: it rehashes raw bytes, re-verifies the receipt signature, checks
  witness coverage, re-derives the lifecycle chain, and rejects tampering.

Holding scope: the same offline requirement as slices 2A/2B. No provider key,
witness host or deployment is real.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
from dataclasses import dataclass
from pathlib import Path

from adf.control.evidence_lifecycle import (
    CAPTURED,
    PENDING,
    SEALED,
    VERIFIED,
    EvidenceLog,
    allowed_transition,
)
from adf.evaluation.raw_capture import RawArtifact
from adf.evaluation.raw_store import ImmutableRawStore
from adf.governance.provider_receipt import (
    ProviderReceipt,
    captured_meta_with_receipt,
    independent_verify_captured,
)
from adf.governance.provider_receipt import (
    issue as issue_receipt,
)
from adf.governance.runtime_image import ContentImage
from adf.governance.witness_server import WitnessClient, WitnessServer


@dataclass(frozen=True)
class Bundle:
    """Serializable raw facts from one synthetic execution, nothing more."""

    run_id: str
    request_id: str
    model_snapshot: str
    completion_raw_b64: str
    raw_digest: str
    plan_digest: str | None
    receipt: dict
    witness: list[dict]
    evidence_records: list[tuple[str, int, str]]
    image_manifest: dict[str, str]
    store_manifest_anchor: str | None


def _b64(b: bytes) -> str:
    import base64

    return base64.b64encode(b).decode()


def _unb64(s: str) -> bytes:
    import base64

    return base64.b64decode(s.encode())


_SYNTHETIC_COMPLETION = json.dumps(
    {
        "run": "bint",
        "tasks": [{"id": "t1", "description": "build it", "estimate_hours": 2.0}],
    },
    sort_keys=True,
    separators=(",", ":"),
).encode()


def build_bundle(
    *,
    run_id: str,
    request_id: str,
    model_snapshot: str,
    provider_secret: bytes,
    image_manifest: dict[str, str],
    nonce: str = "fixed-nonce",
    with_receipt: bool = True,
    with_witness: bool = True,
) -> tuple[Bundle, dict]:
    """Drive a synthetic execution through the real persisted components.

    Returns (bundle, artifacts) where artifacts holds the temp dir / stores so a
    test can re-inspect them.
    """
    plan_digest = hashlib.sha256(_SYNTHETIC_COMPLETION).hexdigest()
    completion_raw = _SYNTHETIC_COMPLETION

    # 1. persisted raw output via the immutable run-scoped store.
    tmpdir = tempfile.mkdtemp(prefix="bint-")
    artifact = RawArtifact(
        run_id=run_id,
        arm="synthetic",
        spec_digest=hashlib.sha256(b"spec").hexdigest(),
        model=model_snapshot,
        inference_config={},
        raw_bytes=completion_raw,
        captured_at_utc="2026-11-13T00:00:00Z",
        parser_version_hardened="bint",
    )
    store = ImmutableRawStore(Path(tmpdir))
    store.write(artifact)

    # 2. provider-signed receipt bound to request + model + completion hash.
    receipt = (
        issue_receipt(request_id, model_snapshot, completion_raw, provider_secret)
        if with_receipt
        else None
    )
    receipt_fields = (
        captured_meta_with_receipt(receipt, run_id=run_id) if receipt else {}
    )

    # 3. witness coverage: PENDING before the run, TAIL after seal.
    witness = WitnessServer()
    client = WitnessClient(witness)
    pending_ids: list[str] = []
    if with_witness:
        pending_ids.append(client.publish_pending(run_id, 1, nonce))

    # 4. evidence lifecycle PENDING -> CAPTURED -> VERIFIED -> SEALED.
    log = EvidenceLog()
    records: list[tuple[str, int, str]] = []
    for i, state in enumerate((PENDING, CAPTURED, VERIFIED, SEALED)):
        rec = log.append(run_id, i + 1, state)
        records.append((run_id, i + 1, state))
        rec_id = hashlib.sha256(rec.link().encode()).hexdigest()
        if state == PENDING:
            pending_ids.append(rec_id)
    if with_witness:
        client.publish_tail(log.anchor)

    # 5. content-addressed image manifest (independent of the runner).
    image = ContentImage(image_manifest)

    return (
        Bundle(
            run_id=run_id,
            request_id=request_id,
            model_snapshot=model_snapshot,
            completion_raw_b64=_b64(completion_raw),
            raw_digest=hashlib.sha256(completion_raw).hexdigest(),
            plan_digest=plan_digest,
            receipt=receipt_fields,
            witness=[{"tag": e["tag"], "value": e["value"]} for e in witness._entries],
            evidence_records=records,
            image_manifest=image_manifest,
            store_manifest_anchor=store.last_anchor(),
        ),
        {"store": store, "witness": witness, "image": image, "dir": tmpdir},
    )


# --- Independent reconstruction (the verifier) ---------------------------------
#
# This is deliberately pure: verify() receives a Bundle + an expected trust pin
# and returns per-requirement verdicts. It never receives a producer PASS field.


@dataclass(frozen=True)
class RequirementVerdict:
    id: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class IntegrationResult:
    ok: bool
    verdicts: tuple[RequirementVerdict, ...]

    def fail(self, req_id: str) -> RequirementVerdict | None:
        return next((v for v in self.verdicts if v.id == req_id and not v.passed), None)


def _digest(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def verify(
    bundle: Bundle,
    expected_trust_pin: str,
    *,
    known_request_ids: frozenset[str] = frozenset(),
    provider_secret: bytes | None = None,
) -> IntegrationResult:
    """Reconstruct every verdict from the raw bundle and independent trust material.

    The independent inputs are the expected trust pin, any previously-seen request
    ids (a replay/reuse guard), and the provider verification secret required to
    validate the receipt SIGNATURE (F1). Nothing here is a producer health/success
    summary: each verdict is derived from underlying bytes, the receipt signature +
    binding, witness-to-chain-anchor binding (F2), the lifecycle chain, and the
    manifest-vs-pin binding.
    """
    verdicts: list[RequirementVerdict] = []
    ok = True

    # O2: raw evidence is internally self-consistent (recompute digest from bytes)
    raw = _unb64(bundle.completion_raw_b64)
    if _digest(raw) != bundle.raw_digest:
        verdicts.append(
            RequirementVerdict("RAW_DIGEST", False, "stored bytes do not match digest")
        )
        ok = False
    else:
        verdicts.append(
            RequirementVerdict("RAW_DIGEST", True, "raw bytes reproduce the digest")
        )

    # O3/O4: receipt SIGNATURE (F1) + binding to request/model/completion (O4)
    rec_fields = bundle.receipt.get("provider_receipt")
    if rec_fields is None:
        verdicts.append(
            RequirementVerdict("RECEIPT_SIGNED", False, "no receipt stored in meta")
        )
        ok = False
    else:
        receipt = ProviderReceipt(**rec_fields)
        recomputed = _digest(raw)
        # F1: the signature MUST be verified by the tested independent component.
        # A present receipt is NOT automatically signed; never set RECEIPT_SIGNED
        # True without a successful cryptographic verification over the recomputed
        # triple. Missing provider secret -> cannot confirm -> fail closed.
        if provider_secret is None:
            verdicts.append(
                RequirementVerdict(
                    "RECEIPT_SIGNED",
                    False,
                    "provider secret absent; signature not verified",
                )
            )
            ok = False
        else:
            comp = independent_verify_captured(bundle.receipt, raw, provider_secret)
            if comp.valid and comp.signature_ok:
                verdicts.append(
                    RequirementVerdict(
                        "RECEIPT_SIGNED",
                        True,
                        "signature verifies over recomputed triple",
                    )
                )
            else:
                verdicts.append(
                    RequirementVerdict(
                        "RECEIPT_SIGNED",
                        False,
                        f"signature does not verify: {'; '.join(comp.reasons)}",
                    )
                )
                ok = False
        bound_ok = (
            receipt.request_id == bundle.request_id
            and receipt.model_snapshot == bundle.model_snapshot
            and receipt.completion_hash == recomputed
        )
        if not bound_ok:
            verdicts.append(
                RequirementVerdict(
                    "RECEIPT_BOUND",
                    False,
                    "receipt not bound to this request/model/completion",
                )
            )
            ok = False
        else:
            verdicts.append(
                RequirementVerdict(
                    "RECEIPT_BOUND", True, "receipt binds request+model+completion"
                )
            )
        # replay guard: a previously-seen request id must be rejected
        if bundle.request_id in known_request_ids:
            verdicts.append(
                RequirementVerdict(
                    "NO_REPLAY", False, "request id already seen (replay)"
                )
            )
            ok = False
        else:
            verdicts.append(
                RequirementVerdict("NO_REPLAY", True, "request id is fresh")
            )

    # O1: witness coverage — the seal must anchor to the recomputed chain (F2)
    # recompute the lifecycle anchor independently from the raw evidence records
    _anchor_log = EvidenceLog()
    for unit, attempt, state in bundle.evidence_records:
        _anchor_log.append(unit, attempt, state)
    expected_anchor = _anchor_log.anchor

    if not bundle.witness:
        verdicts.append(RequirementVerdict("WITNESSED", False, "no witness entries"))
        ok = False
    else:
        tails = [e for e in bundle.witness if e["tag"] == "TAIL"]
        matched = any(e["value"] == expected_anchor for e in tails)
        verdicts.append(
            RequirementVerdict(
                "WITNESSED",
                matched,
                "TAIL matches the recomputed chain anchor"
                if matched
                else "no TAIL matches the chain anchor",
            )
        )
        if not matched:
            ok = False

    # O5: lifecycle chain is legal and reaches SEAL (re-derive, not trust logs)
    prev: dict[str, str] = {}
    chain_ok = True
    for unit, _attempt, state in bundle.evidence_records:
        prior = prev.get(unit)
        if prior is not None and not allowed_transition(prior, state):
            chain_ok = False
        prev[unit] = state
    terminal = prev.get(bundle.run_id)
    if chain_ok and terminal == SEALED:
        verdicts.append(RequirementVerdict("LIFECYCLE", True, "chain legal and sealed"))
    else:
        verdicts.append(
            RequirementVerdict(
                "LIFECYCLE", False, f"chain illegal or terminal={terminal}"
            )
        )
        ok = False

    # O5: image manifest is pinned in the independently-held trust root
    manifest_pin = _digest(
        "\n".join(f"{k}={v}" for k, v in sorted(bundle.image_manifest.items())).encode()
    )
    if manifest_pin != expected_trust_pin:
        verdicts.append(
            RequirementVerdict(
                "IMAGE_PINNED", False, "image manifest not pinned in trust root"
            )
        )
        ok = False
    else:
        verdicts.append(
            RequirementVerdict("IMAGE_PINNED", True, "image manifest pinned")
        )

    return IntegrationResult(ok=ok, verdicts=tuple(verdicts))
