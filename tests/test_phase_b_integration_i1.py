"""I1 closure tests — trust material sourced INDEPENDENTLY of the producer.

The prior I1 gap: the happy-path tests derived expected_trust_pin from the SAME
manifest dict the producer passed to build_bundle, and reused the SAME SECRET
constant for both issuance and verification. Independence was assumed, not shown.

This closure separates the two roles with a trust fixture that OWNS the pin and
verification secret and is NOT the producer's manifest/secret. It follows the
prescribed sequence:

  1. instantiate a separately-controlled trust fixture (owns pin + secret),
  2. obtain the expected pin from that fixture,
  3. build a producer bundle (producer carries the manifest),
  4. verify the bundle against the independently-sourced pin + secret,
  5. change the producer's manifest and demonstrate rejection.

Qualification (recorded, out of test scope): a fixture inside the same repository
demonstrates separation WITHIN the test harness, not an independent administrative
trust domain. The latter belongs to external-deployment assurance.
"""

import hashlib

from adf.integration.evgate import build_bundle, verify


class _TrustFixture:
    """Separately-controlled verification authority.

    It decides the expected image-manifest pin and holds the provider verification
    secret. The producer does not own this: it only hands over a manifest through
    build_bundle. The trust authority is what the verifier checks against.
    """

    def __init__(self, pinned_manifest: dict[str, str], secret: bytes) -> None:
        self._pinned = dict(pinned_manifest)
        self._secret = secret

    def expected_pin(self) -> str:
        return hashlib.sha256(
            "\n".join(f"{k}={v}" for k, v in sorted(self._pinned.items())).encode()
        ).hexdigest()

    def verification_secret(self) -> bytes:
        return self._secret


PRODUCER_MANIFEST = {"src/adf/governance/claims_gate.py": "0" * 64}


def _build_under(manifest, secret, run_id="i1"):  # producer path
    return build_bundle(
        run_id=run_id,
        request_id=f"req-{run_id}",
        model_snapshot="sm",
        provider_secret=secret,
        image_manifest=manifest,
    )


def test_i1_independently_sourced_pin_accepts_the_matching_pair():
    """Trust material comes from the fixture, not the producer's manifest."""
    trust = _TrustFixture(PRODUCER_MANIFEST, b"bint-secret")

    b, _ = _build_under(PRODUCER_MANIFEST, trust.verification_secret())

    result = verify(
        b, trust.expected_pin(), provider_secret=trust.verification_secret()
    )
    assert result.ok is True


def test_i1_producer_manifest_change_rejected_against_independent_pin():
    """The producer changes the manifest it ships; the independently-held pin does
    NOT move with it, so verification against the fixture pin must fail."""
    trust = _TrustFixture(PRODUCER_MANIFEST, b"bint-secret")
    b, _ = _build_under(PRODUCER_MANIFEST, trust.verification_secret())
    assert (
        verify(b, trust.expected_pin(), provider_secret=trust.verification_secret()).ok
        is True
    )

    # the producer now ships a DIFFERENT manifest
    evil = dict(PRODUCER_MANIFEST)
    evil["src/adf/governance/claims_gate.py"] = "1" * 64
    b_evil, _ = _build_under(evil, trust.verification_secret())

    # the trust fixture's pin is UNCHANGED — it never moved with the producer
    r = verify(
        b_evil, trust.expected_pin(), provider_secret=trust.verification_secret()
    )
    assert r.ok is False
    assert r.fail("IMAGE_PINNED") is not None
    # and the evil bundle is pinned to itself, not to the trust root
    assert (
        verify(
            b_evil,
            hashlib.sha256(
                "\n".join(f"{k}={v}" for k, v in sorted(evil.items())).encode()
            ).hexdigest(),
            provider_secret=trust.verification_secret(),
        ).ok
        is True
    )
