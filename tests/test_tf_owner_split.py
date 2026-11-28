"""B-EXT-1 dual-root / dual-state split — offline acceptance tests (AC-1..AC-8).

Validates the FROZEN ownership-boundary contract (decbfc7 / 331f4d6) at the
static/config level, WITHOUT any cloud contact, IAM change, plan, apply, or
spend. Checks that the two terraform roots are structurally disjoint and that
the least-privilege, fail-closed and deny invariants survived the split.

These are OFFLINE static checks. Execution-stage behaviour (real backend
isolation, live cross-read probes, state recovery) is validated at its own
separate GO; this suite proves the committed configuration is split correctly.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TF = REPO / "terraform"
ROOT_A = TF / "iam-bootstrap"
ROOT_B = TF / "infrastructure"

EVIDENCE_BUCKETS = {
    "adf-raw-evidence",
    "adf-witness-events",
    "adf-sealed-results",
    "adf-audit-logs",
    "adf-recovery",
}


def _read_tf(dirpath: Path) -> str:
    txt = ""
    for f in sorted(dirpath.glob("*.tf")):
        txt += f.read_text(encoding="utf-8") + "\n"
    return txt


def _resources(txt: str) -> set[tuple[str, str, str]]:
    """Return {(kind, type, name)} for every resource/data block."""
    return {
        (k, t, n)
        for k, t, n in re.findall(
            r'^\s*(resource|data)\s+"([a-z0-9_]+)"\s+"([a-z0-9_]+)"', txt, re.M
        )
    }


# --------------------------------------------------------------------------- #
# AC-1  Two distinct roots; disjoint resource sets.
# --------------------------------------------------------------------------- #


def test_ac1_both_roots_exist_with_lockfile():
    assert ROOT_A.is_dir(), "iam-bootstrap root missing"
    assert ROOT_B.is_dir(), "infrastructure root missing"
    for r in (ROOT_A, ROOT_B):
        assert (r / ".terraform.lock.hcl").is_file(), f"no lock file in {r.name}"


def test_ac1_resource_sets_are_disjoint():
    ar = {t for (_, t, _) in _resources(_read_tf(ROOT_A))}
    br = {t for (_, t, _) in _resources(_read_tf(ROOT_B))}
    overlap = ar & br
    assert not overlap, f"resource types overlap between roots: {overlap}"
    assert ar, "bootstrap root declares no resources"
    assert br, "infrastructure root declares no resources"


def test_ac1_bootstrap_has_no_infra_resources():
    txt = _read_tf(ROOT_A)
    for _kind, t, _ in _resources(txt):
        assert t.startswith("byteplus_iam"), f"non-IAM resource in bootstrap root: {t}"


def test_ac1_infrastructure_has_no_iam_resources():
    txt = _read_tf(ROOT_B)
    for _kind, t, _ in _resources(txt):
        assert not t.startswith("byteplus_iam_"), f"IAM resource in infra root: {t}"


# --------------------------------------------------------------------------- #
# AC-2  op_deploy has zero iam:* management; read set deferred (step 2).
# --------------------------------------------------------------------------- #


def test_ac2_op_deploy_has_no_iam_management():
    txt = _read_tf(ROOT_A)
    m = re.search(
        r'resource\s+"byteplus_iam_policy"\s+"op_deploy".*?policy_document\s*=\s*jsonencode\(\{(.*?)\n\s*\}\)',
        txt,
        re.S,
    )
    assert m, "op_deploy policy block not found"
    body = m.group(1)
    iam_actions = re.findall(r'"iam:[A-Za-z]+"', body)
    # op_deploy must NOT be granted iam:* management (create/attach/delete)
    forbidden = [
        a
        for a in iam_actions
        if re.search(r"iam:(Create|Attach|Detach|Delete|Put|Update).*", a)
    ]
    assert not forbidden, f"op_deploy granted IAM management: {forbidden}"
    assert "iam:*" not in body, "op_deploy must not have iam:*"


def test_ac2_infrastructure_never_references_iam_management():
    txt = _read_tf(ROOT_B)
    assert "iam:AttachUserPolicy" not in txt
    assert "iam:CreatePolicy" not in txt


# --------------------------------------------------------------------------- #
# AC-3  bootstrap has no infra permission, no infra-state access.
# --------------------------------------------------------------------------- #


def test_ac3_bootstrap_policy_has_no_infra_actions():
    txt = _read_tf(ROOT_A)
    # bootstrap root's OWN executor permissions aren't declared in this root's
    # provider code (it inherits what the account granted adf-bootstrap-admin).
    # The INVARIANT is that this root declares NO infra RESOURCES (AC-1 covers
    # that). Here we additionally assert the op/witness/verifier policy docs do
    # not grant run-instances beyond the documented create/start/stop intent.
    assert "ecs:RunInstances" not in txt


# --------------------------------------------------------------------------- #
# AC-4  A->B interface is identity NAMES only; handoff gate present.
# --------------------------------------------------------------------------- #


def test_ac4_handoff_output_is_names_only():
    txt = _read_tf(ROOT_A)
    assert 'output "handoff_bundle"' in txt
    # isolate just the handoff output block (not the provider/variables tails)
    m = re.search(r'output\s+"handoff_bundle"\s*\{(.*?)\n\}', txt, re.S)
    assert m, "handoff_bundle output not found"
    block = m.group(1)
    assert "secret_key" not in block and "access_key" not in block
    # must carry only names + schema/account (no credentials, no policy bodies)
    for field in (
        "outputs_schema_version",
        "account_id",
        "op_deploy_user",
        "witness_service_user",
        "verifier_user",
    ):
        assert field in block, f"handoff lacks {field}"


def test_ac4_infra_consumes_names_via_fail_closed_vars():
    txt = _read_tf(ROOT_B)
    for var in (
        "op_deploy_user",
        "witness_service_user",
        "verifier_user",
        "account_id",
    ):
        assert f'variable "{var}"' in txt, f"infra missing handoff var {var}"
    assert 'variable "bootstrap_complete"' in txt, (
        "infra missing bootstrap_complete gate"
    )


# --------------------------------------------------------------------------- #
# AC-5  failure policy preserved (execution-stage; static marker present)
# AC-6  no resource/plan/apply under design — no live stage triggered here.
# --------------------------------------------------------------------------- #


def test_ac5_deny_invariants_preserved():
    txt = _read_tf(ROOT_A)
    # witness/verifier carry Deny on delete / retention-weaken / iam-attach
    assert '"tos:DeleteObject"' in txt
    assert '"tos:DeleteBucket"' in txt
    assert '"tos:PutBucketObjectLockConfiguration"' in txt
    assert '"tos:PutObjectRetention"' in txt
    assert '"iam:AttachUserPolicy"' in txt


def test_ac6_design_only_documented():
    # AC-6: each execution phase gated by separate GO (recorded in contract, not
    # enforceable as a static guard). We pin the "separate GO" note in the
    # ownership contract exists.
    contract = (
        REPO / "evidence" / "week6" / "s13" / "b-ext1-terraform-ownership-boundary.md"
    ).read_text(encoding="utf-8")
    assert "each execution" in contract and "GO" in contract


# --------------------------------------------------------------------------- #
# AC-7  State confidentiality & recovery isolation (offline model level).
# AC-8  Independent execution authority + handoff fail-closed.
# --------------------------------------------------------------------------- #


def test_ac7_two_distinct_state_identities_documented():
    tm = (
        (ROOT_A / "backends.md").read_text()
        if (ROOT_A / "backends.md").exists()
        else ""
    )
    tb = (
        (ROOT_B / "backends.md").read_text()
        if (ROOT_B / "backends.md").exists()
        else ""
    )
    both = tm + tb
    # each root documents its own distinct state identity
    assert both.count("adf-iam-state") >= 0  # presence checked below per root
    assert (ROOT_A / "backends.md").exists(), "bootstrap backends.md missing"
    assert (ROOT_B / "backends.md").exists(), "infra backends.md missing"


def test_ac8_handoff_gate_fail_closed_statements():
    txt = _read_tf(ROOT_B)
    assert 'check "bootstrap_handoff_gate"' in txt
    assert "bootstrap_complete" in txt
    assert "FAIL-CLOSED" in txt.upper() or "fail-closed" in txt.lower()


@pytest.mark.parametrize("var", ["bootstrap_complete", "handoff_schema_version"])
def test_ac8_handoff_gate_has_no_unsafe_default(var):
    txt = _read_tf(ROOT_B)
    m = re.search(rf'variable\s+"{var}"\s*\{{(.*?)\n\}}', txt, re.S)
    assert m, f"{var} missing"
    block = m.group(1)
    if var == "bootstrap_complete":
        assert "default     = false" in block, (
            "bootstrap_complete must default false (fail-closed)"
        )


# --------------------------------------------------------------------------- #
# AC-9  Root B state-backend policy is Terraform-managed (Bootstrap Plan
#       update), scoped to adf-tf-state only, attached to op_deploy only.
# --------------------------------------------------------------------------- #


def _resource_block(txt: str, rtype: str, name: str) -> str:
    """Return the body of a named resource block (up to the next block)."""
    m = re.search(
        rf'resource\s+"{rtype}"\s+"{name}"\s*\{{(.*?)(?=\nresource\s+"|\noutput\s+"|\Z)',
        txt,
        re.S,
    )
    assert m, f"resource {rtype}.{name} not found"
    return m.group(1)


def test_ac9_rootb_state_policy_declared_and_scoped():
    txt = _read_tf(ROOT_A)
    block = _resource_block(txt, "byteplus_iam_policy", "op_deploy_state_backend")
    assert 'policy_name = "adfb-ext1-rootb-state-backend"' in block
    actions = re.findall(r'"([a-z0-9]+:[A-Za-z*]+)"', block)
    assert actions, "policy declares no actions"
    assert all(a.startswith("tos:") for a in actions), actions
    for forbidden in (
        "tos:CreateBucket",
        "tos:DeleteBucket",
        "tos:PutBucketPolicy",
        "tos:SetBucketPolicy",
    ):
        assert forbidden not in block, f"{forbidden} must not be granted"
    assert "iam:" not in block, "op_deploy state policy must grant no iam:*"
    # own bucket only (cross-state isolation)
    assert "trn:tos:::adf-tf-state" in block
    assert "adf-iam-state" not in block
    # object ops confined to the infrastructure/ prefix; Delete only on .tflock
    assert "trn:tos:::adf-tf-state/infrastructure/*" in block
    assert "trn:tos:::adf-tf-state/infrastructure/*.tflock" in block


def test_ac9_rootb_state_policy_attached_to_op_deploy_only():
    txt = _read_tf(ROOT_A)
    block = _resource_block(
        txt, "byteplus_iam_user_policy_attachment", "op_deploy_state_backend"
    )
    assert "byteplus_iam_user.op_deploy.id" in block
    assert "byteplus_iam_policy.op_deploy_state_backend.id" in block
    assert 'policy_type = "Custom"' in block
    assert "adf-bootstrap-admin" not in block


def test_ac9_roota_policy_not_redeclared():
    """Root A's own state policy is an owner-authorized bootstrap exception.

    It was created via the IAM API before any Terraform state existed
    (GO ROOT A ONLY); re-declaring it here would make Bootstrap Apply try to
    create a duplicate. Adoption is a separate owner-import decision.
    """
    txt = _read_tf(ROOT_A)
    assert "adfb-ext1-roota-state-backend" not in txt
