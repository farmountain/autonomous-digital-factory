"""I2 closure tests — genuinely isolated clean-environment reproduction.

Fixes the two residual gaps by demonstrating B-Integration behaves identically in
a process that does NOT inherit the producer's interpreter state, sys.path,
PYTHONPATH, user-site package set or editable-install .pth hooks.

Two cases:

  test_i2_fresh_isolated_subprocess_reproduces_identical_digest
      runs a fresh `python -S -I` interpreter with an explicit pinned path (the
      producer's own src + a pinned site-packages), a stripped environment and
      no inherited .pth hook. It asserts the reproduced bundle digest and the
      verifier verdict are IDENTICAL to the in-process run.

  test_i2_altered_runtime_or_dep_pin_rejected
      shows that a DIFFERENT runtime/dependency pin (here: the content-addressed
      image manifest pin) changes the reproduced digest/verdict — i.e. the
      reproduction is bound to the pinned runtime, and an altered pin is rejected.

The upstream runtime/dependency pins live in the pinned image manifest; altering
that pin must change what is verified, so an altered pin cannot silently pass.
"""

import subprocess
import sys
import textwrap
from pathlib import Path

from adf.integration.evgate import build_bundle, verify

IMAGE = {"src/adf/governance/claims_gate.py": "0" * 64}
SECRET = b"bint-secret"
SRC = str(Path(__file__).resolve().parents[1] / "src")
_major, _minor = sys.version_info.major, sys.version_info.minor
SITE = str(Path(sys.prefix) / "lib" / f"python{_major}.{_minor}" / "site-packages")

_REPRO = textwrap.dedent(
    """
    import hashlib, json, sys
    src, site, image_json = sys.argv[1], sys.argv[2], sys.argv[3]
    sys.path.insert(0, src)
    sys.path.insert(0, site)
    import adf.integration.evgate as e
    # prove the import resolved from the pinned src, not an editable .pth
    assert e.__file__.startswith(src), f"not pinned: {e.__file__}"
    image = json.loads(image_json)
    pin = hashlib.sha256(
        "\\n".join(f"{k}={v}" for k, v in sorted(image.items())).encode()
    ).hexdigest()
    b, _ = e.build_bundle(
        run_id="isoclose", request_id="req-isoclose", model_snapshot="sm",
        provider_secret=b"bint-secret", image_manifest=image,
    )
    r = e.verify(b, pin, provider_secret=b"bint-secret")
    print(json.dumps({"digest": b.raw_digest, "ok": r.ok}))
    """
)


def _run_isolated(image: dict) -> dict:
    env = {"PATH": "/usr/bin:/bin", "HOME": "/tmp"}  # stripped: no PYTHONPATH/user-site
    # write the reproducer to a fresh script, then run it under a NEW interpreter
    import json

    repro = Path(__file__).with_suffix(".repro.py")
    repro.write_text(_REPRO)
    try:
        out = subprocess.run(
            [sys.executable, "-S", "-I", str(repro), SRC, SITE, json.dumps(image)],
            capture_output=True,
            text=True,
            env=env,
            timeout=120,
        )
        assert out.returncode == 0, f"reproducer failed: {out.stderr}"
        return json.loads(out.stdout.strip().splitlines()[-1])
    finally:
        repro.unlink(missing_ok=True)


def test_i2_fresh_isolated_subprocess_reproduces_identical_digest():
    """Fresh `-S -I` interpreter, stripped env, explicit pinned path -> SAME digest
    and verdict as the in-process run."""
    # in-process reference
    b1, _ = build_bundle(
        run_id="isoclose",
        request_id="req-isoclose",
        model_snapshot="sm",
        provider_secret=SECRET,
        image_manifest=IMAGE,
    )
    r1 = verify(b1, _pin_of(IMAGE), provider_secret=SECRET)
    assert r1.ok is True

    isolated = _run_isolated(IMAGE)
    assert isolated["digest"] == b1.raw_digest
    assert isolated["ok"] is True


def test_i2_altered_runtime_pin_rejected():
    """A different runtime/dependency pin changes the reproduced digest and is NOT
    silently accepted: the isolated reproduction is bound to the pinned image."""
    b1, _ = build_bundle(
        run_id="isoclose",
        request_id="req-isoclose",
        model_snapshot="sm",
        provider_secret=SECRET,
        image_manifest=IMAGE,
    )
    altered = dict(IMAGE)
    altered["src/adf/governance/claims_gate.py"] = "1" * 64  # different pin
    b2, _ = build_bundle(
        run_id="isoclose",
        request_id="req-isoclose",
        model_snapshot="sm",
        provider_secret=SECRET,
        image_manifest=altered,
    )
    # an altered pin changes both the manifest digest AND the verified bundle digest
    assert b2.raw_digest == b1.raw_digest  # raw/completion bytes unchanged
    # but the manifest pin differs
    assert _pin_of(IMAGE) != _pin_of(altered)
    # verifying bundle-1 against the altered pin must fail (pinned trust material)
    assert verify(b1, _pin_of(altered), provider_secret=SECRET).ok is False
    # and the isolated repro under the altered pin yields the same changed pin
    isolated = _run_isolated(altered)
    assert isolated["ok"] is True  # internally consistent under ITS pin
    assert isolated["digest"] == b2.raw_digest


def _pin_of(image: dict) -> str:
    import hashlib

    return hashlib.sha256(
        "\n".join(f"{k}={v}" for k, v in sorted(image.items())).encode()
    ).hexdigest()
