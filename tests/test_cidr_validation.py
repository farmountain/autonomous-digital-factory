"""Negative/positive CIDR validation tests for the B-EXT-1 fail-closed guard.

These tests do NOT re-implement the validation. They extract the real
``validation { condition = ... }`` expression for ``shared_egress_cidr`` from
``terraform/infrastructure/variables.tf`` (the infrastructure root) and evaluate
that exact expression against a case matrix using ``terraform console``. Broad
CIDRs (``/0``-``/8``, IPv4 and IPv6) and invalid CIDRs must evaluate to ``false``
(rejected); narrow valid host/prefix CIDRs (IPv4 ``/9``-``/32``, IPv6
``/9``-``/128``) must evaluate to ``true`` (accepted).

Note (2026-11-14): the two prior per-node variables (``machine_a_cidr``/
``machine_b_cidr``) were removed and replaced by a single ``shared_egress_cidr``
because Machine A and Machine B share one public NAT egress and the SG must not
fake two-machine separation with identical /32 rules. This test now targets the
single shared-egress variable in the infrastructure root (dual-root split).

Requires the pinned Terraform CLI (1.9.5); the test resolves it from $PATH or
the known scratch location and SKIPs (never FAILS) when it is absent, so a
missing toolchain does not masquerade as a passing gate. No `terraform plan`,
no provider, no cloud contact: `terraform console` evaluates expressions only.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
VARIABLES_TF = REPO / "terraform" / "infrastructure" / "variables.tf"

# (label, cidr, expected_condition_value) — expected True = accept, False = reject
CASES = [
    ("ipv4-broad-any", "0.0.0.0/0", False),
    ("ipv4-broad-8", "10.0.0.0/8", False),
    ("ipv6-broad-any", "::/0", False),
    ("ipv6-broad-8", "2001:db8::/8", False),
    ("invalid-empty", "", False),
    ("invalid-no-slash", "notacidr", False),
    ("invalid-no-slash-ip", "203.0.113.5", False),
    ("invalid-garbage", "10.0.0.0/garbage", False),
    ("invalid-octet", "999.1.1.1/24", False),
    ("invalid-prefix-33", "10.0.0.0/33", False),
    ("invalid-ipv4-in-v6range", "10.0.0.0/128", False),
    ("ipv4-narrow-16", "10.0.0.0/16", True),
    ("ipv4-host-32", "203.0.113.5/32", True),
    ("ipv4-prefix-29", "203.0.113.9/29", True),
    ("ipv6-host-128", "2001:db8::42/128", True),
    ("ipv6-narrow-64", "2001:db8::/64", True),
    ("ipv6-boundary-9", "2001:db8::/9", True),
]


def _resolve_terraform() -> str | None:
    from_env = shutil.which("terraform")
    if from_env:
        return from_env
    scratch = Path.home() / ".hermes/profiles/coding/cache/scratch/terraform/terraform"
    if scratch.is_file():
        return str(scratch)
    # common installs
    for cand in ("/usr/local/bin/terraform", "/usr/bin/terraform"):
        p = Path(cand)
        if p.is_file():
            return str(p)
    return None


def _condition_for(name: str) -> str:
    """Extract the first validation condition expression for the named variable."""
    text = VARIABLES_TF.read_text()
    # find the variable block
    m = re.search(rf'variable\s+"{re.escape(name)}"\s*\{{(.*?)\n\}}', text, re.S)
    assert m, f"variable {name} not found in variables.tf"
    block = m.group(1)
    cond = re.search(r"condition\s*=\s*(.*?)\n\s*error_message", block, re.S)
    assert cond, f"no validation condition for {name}"
    return cond.group(1).strip()


def _eval_condition(terraform: str, condition: str, cidr: str) -> bool:
    """Evaluate the committed condition for one CIDR via `terraform console`.

    Returns the clean boolean ONLY when terraform exits 0 and prints exactly
    ``true`` or ``false``. Any execution error (non-zero exit, unexpected
    stderr, or stdout that is not a bare boolean) raises AssertionError so a
    console failure is never misread as a valid ``false``.
    """
    # Substitute the variable reference with the quoted literal CIDR.
    expr = condition.replace("var.shared_egress_cidr", f'"{cidr}"')
    with tempfile.TemporaryDirectory() as td:
        # empty config; console evaluates expressions with no providers/init
        (Path(td) / "main.tf").write_text("# empty")
        out = subprocess.run(
            [terraform, "console"],
            cwd=td,
            input=expr + "\n",
            capture_output=True,
            text=True,
            timeout=120,
        )
    text = out.stdout.strip()
    if out.returncode != 0:
        raise AssertionError(
            f"terraform console exit={out.returncode} evaluating '{expr}': "
            f"stderr={out.stderr.strip()[:200]!r}"
        )
    # Independent stderr guard: a console that exits 0 and prints a boolean but
    # ALSO wrote a warning/error to stderr must not be accepted as a clean
    # result — otherwise a execution error can be misread as a valid boolean.
    if out.stderr.strip():
        raise AssertionError(
            f"terraform console wrote to stderr for '{expr}': "
            f"{out.stderr.strip()[:200]!r}"
        )
    # A conditional expression is complete only for a given branch — but a stray
    # preamble/parse notice would make stdout not exactly the boolean.
    if text not in ("true", "false"):
        raise AssertionError(
            f"terraform console did not return a bare boolean for '{expr}': "
            f"stdout={text!r} stderr={out.stderr.strip()[:200]!r}"
        )
    return text == "true"


@pytest.mark.skipif(
    _resolve_terraform() is None,
    reason="terraform CLI not available (offline gate SKIP, not FAIL)",
)
@pytest.mark.parametrize("var_name", ["shared_egress_cidr"])
@pytest.mark.parametrize(
    "label,cidr,expected",
    [(c[0], c[1], c[2]) for c in CASES],
    ids=[c[0] for c in CASES],
)
def test_cidr_validation(var_name: str, label: str, cidr: str, expected: bool) -> None:
    tf = _resolve_terraform()
    assert tf
    cond = _condition_for(var_name)
    assert _eval_condition(tf, cond, cidr) is expected, (
        f"{var_name}={cidr}: expected {'accept' if expected else 'reject'}"
    )


def test_cidr_variables_have_no_default() -> None:
    """Fail-closed: a broad default must not silently stand. No default may exist."""
    text = VARIABLES_TF.read_text()
    for name in ("shared_egress_cidr",):
        m = re.search(rf'variable\s+"{re.escape(name)}"\s*\{{(.*?)\n\}}', text, re.S)
        assert m, f"variable {name} missing"
        assert "default =" not in m.group(1) and "default=" not in m.group(1), (
            f"{name} must have NO default (fail-closed, no broad default)"
        )


def test_condition_rejects_broad_and_accepts_narrow() -> None:
    """One positive+negative control reading the real expression directly."""
    tf = _resolve_terraform()
    if tf is None:
        pytest.skip("terraform CLI not available")
    for name in ("shared_egress_cidr",):
        cond = _condition_for(name)
        assert _eval_condition(tf, cond, "0.0.0.0/0") is False, (
            f"{name}: /0 must reject"
        )
        assert _eval_condition(tf, cond, "203.0.113.5/32") is True, (
            f"{name}: /32 must accept"
        )
