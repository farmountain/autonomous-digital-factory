#!/usr/bin/env python3
"""ADF live end-to-end gate: process boundaries, databases, telemetry, release.

Every stage is independent and reports its own verdict. Exit code is 0 only when
all enabled stages pass. Stages that need a service are marked SKIP when the
service is absent; a skip is not a pass.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adf.cec.constitution import GateResult  # noqa: E402
from adf.cec.controller import Controller  # noqa: E402
from adf.ops.release import CanaryRelease, LocalService, ReleaseStatus, probe  # noqa: E402
from adf.ops.slo import Slo, measure  # noqa: E402
from adf.ops.slo import evaluate as evaluate_slo  # noqa: E402
from adf.ops.telemetry import OtlpHttpExporter  # noqa: E402

RESULTS: list[dict] = []


def record(name: str, status: str, detail: str = "") -> None:
    RESULTS.append({"name": name, "status": status, "detail": detail})
    print(status, name, "|", detail)


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def run_command(
    args: list[str], payload: dict | None = None, timeout: int = 180
) -> tuple[int, str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    completed = subprocess.run(
        args,
        cwd=ROOT,
        input=json.dumps(payload) if payload is not None else None,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )
    return completed.returncode, completed.stdout, completed.stderr


SPEC = {
    "goal": {"statement": "Build an expense service", "success_measures": ["works"]},
    "requirements": [
        {
            "id": "R1",
            "description": "Submit expenses",
            "priority": "HIGH",
            "acceptance_criteria": [
                {
                    "id": "AC-1",
                    "given": "A request",
                    "when": "Submitted",
                    "then": "Created",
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
            "given": "A request",
            "when": "Submitted",
            "then": "Created",
            "verification_method": "test",
            "measurable": True,
            "security_critical": False,
        }
    ],
    "version": "1.0.0",
    "max_budget": 1000.0,
    "max_duration_days": 2.0,
}


def stage_pipeline() -> None:
    from adf.e2e.pipeline import run_scenario

    report = run_scenario()
    failing = [stage.name for stage in report.stages if not stage.passed]
    record("pipeline", "PASS" if report.passed else "FAIL", f"failing={failing}")


def stage_verifier() -> None:
    plan = {
        "goal": "Build an expense service",
        "assumptions": [],
        "requirement_ids": ["R1"],
        "tasks": [
            {
                "id": "T1",
                "title": "Task T1",
                "description": "",
                "dependencies": [],
                "acceptance_criteria_ids": ["AC-1"],
                "estimated_hours": 2.0,
                "risk_score": 0.1,
            }
        ],
        "max_budget": 1000.0,
        "max_duration_days": 2.0,
    }
    code, out, err = run_command(
        [sys.executable, "-m", "adf.verifier"],
        {"specification": SPEC, "plan": plan},
        timeout=60,
    )
    parsed = json.loads(out) if out.strip().startswith("{") else {}
    record(
        "verifier_cli",
        "PASS" if code == 0 and parsed.get("ok") else "FAIL",
        f"rc={code} ok={parsed.get('ok')} {err[:80]}",
    )


def stage_mcp() -> None:
    state = Path(tempfile.mkdtemp(prefix="adf-mcp-")) / "state.json"
    state.write_text(
        json.dumps(
            {
                "tasks": {},
                "plans": {},
                "artifacts": {},
                "executions": {},
                "evidence": [],
            }
        )
    )
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), ADF_STATE_FILE=str(state))
    process = subprocess.Popen(
        [sys.executable, "-m", "adf.mcp.readonly_server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )
    try:

        def rpc(request: dict) -> dict:
            process.stdin.write(json.dumps(request) + "\n")
            process.stdin.flush()
            return json.loads(process.stdout.readline())

        init = rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        tools = rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = {tool["name"] for tool in tools["result"]["tools"]}
        call = rpc(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "adf_get_task", "arguments": {"task_id": "ADF-E2E"}},
            }
        )
        ok = (
            init["result"]["serverInfo"]["name"] == "adf-readonly"
            and len(names) == 5
            and all(name.startswith("adf_get_") for name in names)
            and "ADF-E2E" in json.dumps(call.get("result", {}))
        )
        record("mcp_stdio", "PASS" if ok else "FAIL", ",".join(sorted(names)))
    finally:
        process.stdin.close()
        process.wait(timeout=10)


def stage_plan_gate() -> None:
    code, out, err = run_command(
        [sys.executable, "scripts/adf_plan_gate_runner.py", "--session", "W13-L1"],
        timeout=180,
    )
    record(
        "plan_gate_runner",
        "PASS" if code == 0 and "W13-L1: PASS" in out else "FAIL",
        f"rc={code} {out.strip()[-80:]}",
    )


def stage_postgres() -> None:
    url = os.environ.get("ADF_TEST_DATABASE_URL", "")
    if not url:
        record("postgres_rls", "SKIP", "ADF_TEST_DATABASE_URL not set")
        return
    import psycopg

    from adf.tenants.models import TenantContext
    from adf.tenants.rls import apply_rls
    from adf.tenants.scoped_store import list_evidence, put_evidence, record_usage

    def ctx(tenant: str) -> TenantContext:
        return TenantContext("u1", "o1", tenant, "p1", ("operator",), f"as-{tenant}")

    suffix = uuid.uuid4().hex[:8]
    with psycopg.connect(url, autocommit=True) as connection:
        apply_rls(connection)
        put_evidence(
            connection, ctx("tenant-a"), f"e2e-{suffix}", "verification", "sha256:x"
        )
        mine = [row[0] for row in list_evidence(connection, ctx("tenant-a"))]
        other = list_evidence(connection, ctx("tenant-b"))
        first = record_usage(connection, ctx("tenant-a"), f"u2-{suffix}", 0.5)
        second = record_usage(connection, ctx("tenant-a"), f"u2-{suffix}", 0.5)
    ok = f"e2e-{suffix}" in mine and other == [] and first and not second
    record(
        "postgres_rls",
        "PASS" if ok else "FAIL",
        f"visible={len(mine)} other={len(other)} idem={first}/{second}",
    )


def stage_telemetry() -> None:
    exporter = OtlpHttpExporter(
        endpoint=os.environ.get("ADF_OTLP_ENDPOINT", "http://127.0.0.1:4318")
    )
    name = f"adf-e2e-{uuid.uuid4().hex[:8]}"
    if not exporter.emit(name, {"stage": "live-e2e"}):
        record("otel_span", "FAIL", "collector rejected the span")
        return
    out_file = Path(os.environ.get("ADF_OTEL_FILE", "/tmp/adf-otel-out.json"))
    deadline = time.time() + 5
    found = False
    while time.time() < deadline and not found:
        if out_file.is_file():
            found = name in out_file.read_text(encoding="utf-8", errors="replace")
        if not found:
            time.sleep(0.1)
    record("otel_span", "PASS" if found else "FAIL", name)


def stage_canary_slo() -> None:
    with tempfile.TemporaryDirectory(prefix="adf-canary-") as workdir:
        base = Path(workdir)
        primary = base / "v1"
        candidate = base / "v2"
        primary.mkdir()
        candidate.mkdir()
        (primary / "index.html").write_text("v1", encoding="utf-8")
        (candidate / "index.html").write_text("v2", encoding="utf-8")
        baseline = LocalService("v1", primary, free_port())
        trial = LocalService("v2", candidate, free_port())
        baseline.start()
        trial.start()
        try:
            release = CanaryRelease(
                primary=baseline.url, candidate=trial.url, samples=3
            )
            status, _ = release.evaluate()
            load = measure(baseline.url, requests=20, concurrency=4)
            slo_ok, reasons = evaluate_slo(Slo(500, 0.0, 20), load)
            trial.stop()
            rolled, detail = release.evaluate()
            ok = (
                status is ReleaseStatus.PROMOTED
                and slo_ok
                and rolled is ReleaseStatus.ROLLED_BACK
                and probe(baseline.url)[0]
            )
            record(
                "canary_slo",
                "PASS" if ok else "FAIL",
                f"promote={status.value} rollback={rolled.value} "
                f"p95={load.percentile(95):.0f}ms {reasons}",
            )
        finally:
            baseline.stop()
            trial.stop()


def main() -> int:
    stage_pipeline()
    stage_verifier()
    stage_mcp()
    stage_plan_gate()
    stage_postgres()
    stage_telemetry()
    stage_canary_slo()

    gates = tuple(
        GateResult(item["name"], item["status"] == "PASS") for item in RESULTS
    )
    verdict, route = Controller().evaluate(gates, spec_present=True)
    record(
        "cec_verdict",
        "PASS" if verdict.value == "ACCEPT" else "FAIL",
        f"{verdict.value}/{route}",
    )

    passed = all(item["status"] == "PASS" for item in RESULTS)
    payload = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "passed": passed,
        "stages": RESULTS,
    }
    out = ROOT / "evidence/e2e/live-e2e.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print("E2E", "PASS" if passed else "FAIL", f"-> {out}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
