"""Executed canary and rollback over real processes (CF-02).

The router holds two real HTTP endpoints. A candidate is promoted only when the
probe succeeds; a failing candidate is rolled back with the primary unchanged.
This is a process-level rehearsal, not an orchestrator deployment.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path


class ReleaseStatus(StrEnum):
    PROMOTED = "PROMOTED"
    ROLLED_BACK = "ROLLED_BACK"


@dataclass
class LocalService:
    name: str
    root: Path
    port: int
    process: subprocess.Popen | None = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> None:
        self.process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "http.server",
                str(self.port),
                "--bind",
                "127.0.0.1",
            ],
            cwd=self.root,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        deadline = time.time() + 5
        while time.time() < deadline:
            try:
                urllib.request.urlopen(self.url, timeout=0.2).read()
                return
            except (urllib.error.URLError, OSError):
                time.sleep(0.05)
        raise RuntimeError(f"{self.name} did not start")

    def stop(self) -> None:
        if self.process is not None:
            self.process.terminate()
            self.process.wait(timeout=5)
            self.process = None


def probe(url: str, timeout: float = 1.0) -> tuple[bool, str]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status == 200, response.read().decode("utf-8", "replace")[
                :200
            ]
    except (urllib.error.URLError, OSError):
        return False, ""


@dataclass
class CanaryRelease:
    primary: str
    candidate: str
    samples: int = 3
    threshold: float = 0.34
    events: list[dict] = field(default_factory=list)

    def evaluate(self) -> tuple[ReleaseStatus, dict]:
        ok = 0
        for _ in range(self.samples):
            passed, _ = probe(self.candidate)
            ok += int(passed)
        failure_rate = 1 - ok / self.samples
        if failure_rate > self.threshold:
            self.events.append(
                {
                    "event": "rollback",
                    "failure_rate": failure_rate,
                    "primary": self.primary,
                }
            )
            return ReleaseStatus.ROLLED_BACK, {"failure_rate": failure_rate}
        self.events.append(
            {
                "event": "promote",
                "failure_rate": failure_rate,
                "candidate": self.candidate,
            }
        )
        return ReleaseStatus.PROMOTED, {"failure_rate": failure_rate}

    def record(self, path: Path) -> None:
        path.write_text(json.dumps(self.events, indent=2), encoding="utf-8")
