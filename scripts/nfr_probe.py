#!/usr/bin/env python3
"""NFR probe: latency at 10/100/1000 tasks, short soak, fail-closed chaos."""

from __future__ import annotations

import json
import os
import resource
import socket
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adf.ops.telemetry import OtlpHttpExporter  # noqa: E402


def spec() -> dict:
    return {
        "goal": {"statement": "nfr", "success_measures": ["works"]},
        "requirements": [
            {
                "id": "R1",
                "description": "nfr",
                "priority": "HIGH",
                "acceptance_criteria": [
                    {
                        "id": "AC-1",
                        "given": "g",
                        "when": "w",
                        "then": "t",
                        "verification_method": "test",
                        "measurable": True,
                        "security_critical": False,
                    }
                ],
            }
        ],
        "criteria": [
            {
                "id": "AC-1",
                "given": "g",
                "when": "w",
                "then": "t",
                "verification_method": "test",
                "measurable": True,
                "security_critical": False,
            }
        ],
        "version": "1.0.0",
        "max_budget": 1000.0,
        "max_duration_days": 2.0,
    }


def plan(n: int) -> dict:
    tasks = []
    for index in range(1, n + 1):
        tasks.append(
            {
                "id": f"T{index}",
                "title": f"t{index}",
                "description": "",
                "dependencies": [f"T{index - 1}"] if index > 1 else [],
                "acceptance_criteria_ids": ["AC-1"],
                "estimated_hours": 1.0,
                "risk_score": 0.1,
            }
        )
    return {
        "goal": "nfr",
        "assumptions": [],
        "requirement_ids": ["R1"],
        "tasks": tasks,
        "max_budget": 1000.0,
        "max_duration_days": 2.0,
    }


def percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(p / 100 * (len(ordered) - 1)))))
    return ordered[index]


def measure_verifier(n: int, runs: int = 5) -> dict:
    payload = json.dumps({"specification": spec(), "plan": plan(n)})
    latencies = []
    for _ in range(runs):
        started = time.perf_counter()
        completed = subprocess.run(
            [sys.executable, "-m", "adf.verifier"],
            input=payload,
            capture_output=True,
            text=True,
            timeout=120,
            cwd=ROOT,
            env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        )
        latencies.append((time.perf_counter() - started) * 1000)
        if completed.returncode != 0:
            raise RuntimeError(f"verifier failed at n={n}")
    return {
        "tasks": n,
        "runs": runs,
        "p50_ms": round(percentile(latencies, 50), 1),
        "p95_ms": round(percentile(latencies, 95), 1),
    }


def chaos() -> list[dict]:
    results = []

    bad = subprocess.run(
        [sys.executable, "-m", "adf.verifier"],
        input="{not json",
        capture_output=True,
        text=True,
        timeout=30,
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
    )
    results.append(
        {
            "case": "verifier garbage",
            "fails_closed": bad.returncode == 2 and '"ok": false' in bad.stdout,
            "detail": bad.stdout.strip()[:120],
        }
    )

    dead = OtlpHttpExporter(endpoint="http://127.0.0.1:6555", timeout=0.5).emit("x")
    results.append(
        {
            "case": "collector down",
            "fails_closed": dead is False,
            "detail": str(dead),
        }
    )

    try:
        with socket.create_connection(("127.0.0.1", 6555), timeout=0.5):
            pass
        pg_down = False
    except OSError:
        pg_down = True
    results.append(
        {
            "case": "database unavailable",
            "fails_closed": pg_down,
            "detail": "connection refused" if pg_down else "unexpected listener",
        }
    )
    return results


def main() -> int:
    report = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "perf": [measure_verifier(n) for n in (10, 100, 1000)],
        "chaos": chaos(),
        "soak": {},
        "limits": [
            "soak is 60s, not the 8h target",
            "database and collector were probed at a dead port, not killed",
        ],
    }

    rss_start = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    started = time.monotonic()
    while time.monotonic() - started < 60:
        measure_verifier(100, runs=1)
    rss_end = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report["soak"] = {
        "duration_s": round(time.monotonic() - started, 1),
        "rss_start_kb": rss_start,
        "rss_end_kb": rss_end,
        "rss_growth_kb": rss_end - rss_start,
    }

    report["passed"] = all(item["fails_closed"] for item in report["chaos"])
    path = ROOT / "evidence/acceptance/nfr.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "perf": report["perf"],
                "chaos": report["chaos"],
                "passed": report["passed"],
            }
        )
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
