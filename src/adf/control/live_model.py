"""Model clients for the live planner (W4-V2).

`ClaudeCLIClient` shells out to the Claude Code CLI (no SDK dependency, same
endpoint the Week 3 experiments used). Anything the client cannot obtain — a
timeout, a non-zero exit, unparseable CLI output — raises so the planner records
a PROVIDER_ERROR outcome instead of inventing a plan.
"""

from __future__ import annotations

import json
import subprocess
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class ModelResponse:
    text: str
    cost_usd: float | None
    latency_s: float
    usage: dict | None = None


class ClaudeCLIClient:
    provider = "claude-cli"

    def __init__(
        self,
        executable: str = "claude",
        model: str = "deepseek-flash",
        timeout: float = 120.0,
    ) -> None:
        self.executable = executable
        self.model = model
        self.timeout = timeout

    def complete(self, prompt: str) -> ModelResponse:
        started = time.monotonic()

        completed = subprocess.run(
            [
                self.executable,
                "-p",
                prompt,
                "--output-format",
                "json",
                "--max-turns",
                "1",
                "--tools",
                "",
            ],
            capture_output=True,
            text=True,
            timeout=self.timeout,
            check=False,
        )
        latency = time.monotonic() - started

        if completed.returncode != 0:
            raise RuntimeError(
                f"model CLI exited {completed.returncode}: {completed.stderr[:200]}"
            )

        payload = json.loads(completed.stdout.strip().splitlines()[-1])

        if payload.get("is_error"):
            raise RuntimeError(f"model reported an error: {payload.get('subtype')}")

        return ModelResponse(
            text=payload.get("result", ""),
            cost_usd=payload.get("total_cost_usd"),
            latency_s=round(latency, 2),
            usage=payload.get("usage"),
        )
