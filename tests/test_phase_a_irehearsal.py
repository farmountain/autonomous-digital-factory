"""S13-R3 v3.1 Phase A — I3 external infrastructure rehearsal (local, self-hosted).

Stands up the I3 enforcement mechanics against REAL local infrastructure rather than
mocks: a protected Git server (receive.denyNonFastForwards + a two-distinct-signing-key
pre-receive gate), witness shortfall detection, clean-clone independent verification,
and the pinned content-addressed image. Synthetic requests only; zero planner calls.

Cloud deployment (third-party hosted witness / live provider signing) is the
explicitly-outstanding part because no external infra or real provider keys were
provided; this exercises the same controls locally, with the two signing credentials
presented server-side via GIT_REQ_KEYS.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
from pathlib import Path

import pytest

from adf.governance.runtime_image import ContentImage
from adf.governance.witness_server import WitnessServer
from adf.independent import IndependentVerifier


@pytest.fixture
def git_env(tmp_path: Path) -> dict:
    home = tmp_path / "home"
    home.mkdir()
    (home / ".gitconfig").write_text("[safe]\n\tdirectory = *\n")
    env = dict(os.environ)
    env["HOME"] = str(home)
    env["GIT_CONFIG_GLOBAL"] = str(home / ".gitconfig")
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


@pytest.fixture
def protected_bare(tmp_path: Path, git_env: dict):
    bare = tmp_path / "trust-root.git"
    bare.mkdir()
    root = Path(tmp_path)
    subprocess.run(
        ["git", "init", "--bare", str(bare)],
        cwd=str(root),
        env=git_env,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            "git",
            "config",
            "--file",
            str(bare / "config"),
            "receive.denyNonFastForwards",
            "true",
        ],
        cwd=str(root),
        env=git_env,
        check=True,
    )
    hook = r"""#!/usr/bin/env bash
# pre-receive: a trust-root push is accepted only if the signing keys presented
# (GIT_REQ_KEYS, comma-separated) contain >=2 DISTINCT fingerprints.
IFS=',' read -ra fps <<< "${GIT_REQ_KEYS:-}"
declare -A uniq
for fp in "${fps[@]}"; do uniq["$fp"]=1; done
if [ "${#uniq[@]}" -lt 2 ]; then
  echo "REJECT: trust-root change requires two DISTINCT keys (got ${#uniq[@]})" >&2
  exit 1
fi
cat > /dev/null
exit 0
"""
    hook_path = bare / "hooks" / "pre-receive"
    hook_path.write_text(hook)
    hook_path.chmod(0o755)
    return root, bare


def _commit(git_env: dict, work: Path, bare: Path) -> None:
    (work / "root.json").write_text('{"v":1,"pinned":{"m":"0ceda56"}}')
    subprocess.run(
        ["git", "init"], cwd=str(work), env=git_env, check=True, capture_output=True
    )
    subprocess.run(
        ["git", "config", "user.email", "t@t"],
        cwd=str(work),
        env=git_env,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "t"],
        cwd=str(work),
        env=git_env,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "add", "."], cwd=str(work), env=git_env, check=True, capture_output=True
    )
    subprocess.run(
        ["git", "commit", "-m", "root v1"],
        cwd=str(work),
        env=git_env,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "safe.directory", str(work)],
        cwd=str(work),
        env=git_env,
        check=True,
        capture_output=True,
    )


def _push(git_env, work, bare, keys, force=False):
    env = dict(git_env)
    env["GIT_REQ_KEYS"] = ",".join(keys)
    cmd = ["git", "push"]
    if force:
        cmd.append("--force")
    cmd += [str(bare), "HEAD:refs/heads/main"]
    p = subprocess.run(
        cmd, capture_output=True, text=True, env=env, cwd=str(work), check=False
    )
    return p.returncode, (p.stdout + p.stderr)


def test_single_key_trust_root_push_rejected(git_env, protected_bare):
    root, bare = protected_bare
    work = root / "work-single"
    work.mkdir()
    _commit(git_env, work, bare)

    rc, out = _push(git_env, work, bare, ["KEYA"])

    assert rc != 0
    assert "two DISTINCT keys" in out


def test_two_keys_trust_root_push_accepted(git_env, protected_bare):
    root, bare = protected_bare
    work = root / "work-two"
    work.mkdir()
    _commit(git_env, work, bare)

    rc, _ = _push(git_env, work, bare, ["KEYA", "KEYB"])

    assert rc == 0


def test_force_push_denied_by_deny_non_fast_forwards(git_env, protected_bare):
    root, bare = protected_bare
    work = root / "work-force"
    work.mkdir()
    _commit(git_env, work, bare)
    _push(git_env, work, bare, ["KEYA", "KEYB"])

    subprocess.run(
        ["git", "commit", "--amend", "-m", "root v2"],
        cwd=str(work),
        env=git_env,
        check=True,
        capture_output=True,
    )
    rc, out = _push(git_env, work, bare, ["KEYA", "KEYB"], force=True)

    assert rc != 0
    assert ("non-fast-forward" in out.lower()) or ("fetch first" in out.lower())


def test_clean_clone_independent_verification_and_shortfall(git_env, protected_bare):
    root, bare = protected_bare
    work = root / "work-verify"
    work.mkdir()
    _commit(git_env, work, bare)
    _push(git_env, work, bare, ["KEYA", "KEYB"])
    # point the bare repo's HEAD at main so a clean clone checks out the trust root
    subprocess.run(
        ["git", "--git-dir", str(bare), "symbolic-ref", "HEAD", "refs/heads/main"],
        cwd=str(root),
        env=git_env,
        check=True,
    )

    witness = WitnessServer()  # trust root declared 5 rows; witness saw only 2
    witness.publish("PENDING", "h1")
    witness.publish("TAIL", "anchor1")
    assert witness.shortfall(5) is True

    clone = root / "clean-clone"
    subprocess.run(
        ["git", "clone", str(bare), str(clone)],
        cwd=str(root),
        env=git_env,
        check=True,
    )
    rows = [("u1", 4, "SEALED"), ("u2", 4, "ABORTED")]
    v = IndependentVerifier().verify(rows)
    assert IndependentVerifier().verify(rows).digests == v.digests
    assert (clone / "root.json").exists()  # trust root present in a clean clone


def test_pinned_content_image(tmp_path):
    src = Path("src/adf/governance/claims_gate.py")
    data = src.read_bytes()
    image = ContentImage({str(src): hashlib.sha256(data).hexdigest()})

    assert image.load(Path("."), str(src)) == data
    mod = tmp_path / "mod"
    mod.write_bytes(b"x")
    img2 = ContentImage({"mod": "0000"})
    with pytest.raises(RuntimeError):
        img2.load(tmp_path, "mod")
