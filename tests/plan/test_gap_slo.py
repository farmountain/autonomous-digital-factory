"""Gap closure — SLO measurement under concurrent load (local endpoint)."""

from __future__ import annotations

import socket
from pathlib import Path

from adf.ops.release import LocalService
from adf.ops.slo import Slo, evaluate, measure


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def service(tmp_path: Path) -> LocalService:
    root = tmp_path / "svc"
    root.mkdir()
    (root / "index.html").write_text("ok", encoding="utf-8")
    return LocalService(name="svc", root=root, port=free_port())


def test_local_service_meets_a_realistic_slo_with_enough_samples(tmp_path: Path):
    target = service(tmp_path)
    target.start()
    try:
        result = measure(target.url, requests=30, concurrency=5)
        assert result.samples == 30
        assert result.errors == 0
        ok, reasons = evaluate(
            Slo(p95_ms=500, max_error_rate=0.0, min_samples=20), result
        )
        assert ok is True, reasons
    finally:
        target.stop()


def test_negative_dead_endpoint_fails_the_error_budget():
    result = measure("http://127.0.0.1:6555", requests=20, concurrency=4, timeout=0.2)
    ok, reasons = evaluate(Slo(p95_ms=500, max_error_rate=0.01), result)
    assert ok is False
    assert any("error rate" in reason for reason in reasons)


def test_negative_too_few_samples_cannot_pass():
    result = measure("http://127.0.0.1:6555", requests=3, concurrency=1, timeout=0.2)
    ok, reasons = evaluate(Slo(p95_ms=500, max_error_rate=1.0, min_samples=20), result)
    assert ok is False
    assert any("samples" in reason for reason in reasons)
