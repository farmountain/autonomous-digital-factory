#!/usr/bin/env python3
"""Gate A baseline: reproduce the ADF acceptance baseline and record evidence.

Runs environment capture, static checks, the full suite, the 61 session gates
with digest verification, and both end-to-end scenarios. Each step records the
exact command, exit code, output digest and duration. The initial git state is
captured before any evidence file is written.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
OUT = ROOT / "evidence" / "acceptance" / "gate-a.json"


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:32]


def git(*args: str) -> str:
    try:
        return subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=15
        ).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def service_up(name: str) -> bool:
    try:
        if name == "postgres":
            with socket.create_connection(("127.0.0.1", 5432), timeout=1):
                return True
        if name == "otlp":
            request = urllib.request.Request(
                "http://127.0.0.1:4318/v1/traces",
                data=b'{"resourceSpans":[]}',
                method="POST",
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(request, timeout=1) as response:
                return response.status == 200
        if name == "hipcortex":
            with urllib.request.urlopen(
                "http://127.0.0.1:3030/health", timeout=1
            ) as response:
                return response.status == 200
    except OSError:
        return False
    return False


RESULTS: list[dict] = []


def step(
    name: str, command: list[str], *, timeout: int = 600, optional: bool = False
) -> int:
    started = time.monotonic()
    try:
        completed = subprocess.run(
            command, cwd=ROOT, capture_output=True, text=True, timeout=timeout
        )
        rc = completed.returncode
        output = (completed.stdout or "") + (completed.stderr or "")
    except subprocess.TimeoutExpired as error:
        rc = 124
        output = f"TIMEOUT {timeout}s {error}"
    duration = round(time.monotonic() - started, 2)
    RESULTS.append(
        {
            "step": name,
            "command": " ".join(command),
            "exit_code": rc,
            "duration_s": duration,
            "output_digest": digest(output),
            "output_tail": output[-1500:],
            "optional": optional,
        }
    )
    print(
        ("PASS" if rc == 0 else ("SKIP" if optional else "FAIL")),
        name,
        f"rc={rc} {duration}s",
    )
    return rc


def main() -> int:
    initial_sha = git("rev-parse", "HEAD")
    initial_dirty = bool(git("status", "--porcelain"))
    env = {
        "captured_at": datetime.now(UTC).isoformat(),
        "commit": initial_sha,
        "dirty_at_start": initial_dirty,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "database_url_configured": bool(os.environ.get("ADF_TEST_DATABASE_URL")),
        "services": {
            name: service_up(name) for name in ("postgres", "otlp", "hipcortex")
        },
        "claude_code": subprocess.run(
            ["claude", "--version"], capture_output=True, text=True, timeout=15
        ).stdout.strip()
        if shutil_which("claude")
        else "not installed",
    }

    step(
        "manifest",
        [
            "bash",
            "-c",
            "git ls-files | grep -v '^docs/evidence/' | xargs sha256sum "
            "| diff -q - docs/evidence/11-manifest.sha256",
        ],
    )
    step("ruff-check", [PY, "-m", "ruff", "check", "."])
    step("ruff-format-check", [PY, "-m", "ruff", "format", "--check", "."])
    step("test-suite", [PY, "-m", "pytest", "-q"], timeout=900)
    step(
        "session-gates", [PY, "scripts/adf_plan_gate_runner.py", "--all"], timeout=1800
    )
    step(
        "session-evidence-verify",
        [PY, "scripts/adf_plan_gate_runner.py", "--verify-all"],
    )
    step(
        "e2e-deterministic",
        [PY, "scripts/adf_e2e.py", "--evidence", "evidence/e2e/local.json"],
    )
    if env["services"]["postgres"] and env["services"]["otlp"]:
        step("e2e-live", [PY, "scripts/adf_live_e2e.py"], timeout=600)
    else:
        RESULTS.append(
            {
                "step": "e2e-live",
                "command": "",
                "exit_code": 0,
                "optional": True,
                "skipped": True,
                "reason": "postgres or otlp not available",
            }
        )

    required = [r for r in RESULTS if not r.get("optional")]
    passed = all(r["exit_code"] == 0 for r in required)
    payload = {
        "gate": "A",
        "passed": passed,
        "commit": initial_sha,
        "dirty_at_start": initial_dirty,
        "recorded_at": datetime.now(UTC).isoformat(),
        "environment": env,
        "steps": RESULTS,
        "summary": {
            "total": len(RESULTS),
            "failed": [r["step"] for r in required if r["exit_code"] != 0],
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print("GATE-A", "PASS" if passed else "FAIL", f"-> {OUT}")
    return 0 if passed else 1


def shutil_which(name: str) -> str | None:
    from shutil import which

    return which(name)


if __name__ == "__main__":
    raise SystemExit(main())
