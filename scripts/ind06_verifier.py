#!/usr/bin/env python3
"""IND-06: cross-family verifier reviews a DeepSeek-generated change, blind."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adf.cec.live import ClaudeCodeClient  # noqa: E402

PROMPT = """You are an independent reviewer. You see only a code change and its
acceptance criteria. Do not assume any claim about correctness. List defects with
severity (S1/S2/S3) and a one-line reproduction. Return JSON only:
{{"issues":[{{"severity":"S1","summary":"...","evidence":"..."}}],"verdict":"ACCEPT|REJECT"}}

Criteria:
- returns the first successful result
- retries only on failure, exponential backoff capped at max_delay
- re-raises the final exception when every attempt fails
- attempts < 1 raises ValueError
- no logging, globals or network

CODE:
{code}

TESTS:
{tests}
"""


def git_show(path: str) -> str:
    return subprocess.run(
        ["git", "show", f"2c6a206:{path}"], capture_output=True, text=True, check=True
    ).stdout


def main() -> int:
    code = git_show("src/adf/ops/retry.py")
    tests = git_show("tests/plan/test_retry.py")
    client = ClaudeCodeClient(
        allowed_tools="",
        timeout=180,
        anthropic=True,
        model="claude-sonnet-4-5-20250929",
    )
    session = client.run(PROMPT.format(code=code, tests=tests), Path.cwd(), max_turns=1)
    text = session.text
    start, end = text.find("{"), text.rfind("}")
    parsed = json.loads(text[start : end + 1]) if start >= 0 else {"raw": text}

    deterministic = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/plan/test_retry.py"],
        capture_output=True,
        text=True,
        cwd=Path(__file__).resolve().parents[1],
    )
    report = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "generator": "deepseek-flash (Claude Code session 3d197a2c)",
        "verifier": "claude-sonnet-4-5-20250929",
        "blinding": "diff and criteria only; no producer claim",
        "model_review": parsed,
        "deterministic": {
            "exit_code": deterministic.returncode,
            "tail": (deterministic.stdout + deterministic.stderr)[-500:],
        },
        "cost_usd": session.cost_usd,
        "session_id": session.session_id,
    }
    path = Path("evidence/acceptance/ind06-verifier.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {"verdict": parsed.get("verdict"), "issues": len(parsed.get("issues", []))}
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
