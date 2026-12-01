"""SLO measurement against a live endpoint (production-readiness).

Latency and error rate are measured from real requests, not estimated. The gate
requires a minimum sample count so a lucky handful cannot pass.
"""

from __future__ import annotations

import statistics
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass


@dataclass(frozen=True)
class Slo:
    p95_ms: float
    max_error_rate: float
    min_samples: int = 20


@dataclass(frozen=True)
class LoadResult:
    samples: int
    errors: int
    latencies_ms: tuple[float, ...]

    @property
    def error_rate(self) -> float:
        return self.errors / self.samples if self.samples else 1.0

    def percentile(self, value: float) -> float:
        if not self.latencies_ms:
            return float("inf")
        ordered = sorted(self.latencies_ms)
        index = min(
            len(ordered) - 1, max(0, int(round(value / 100 * (len(ordered) - 1))))
        )
        return ordered[index]

    @property
    def p50(self) -> float:
        return (
            statistics.median(self.latencies_ms) if self.latencies_ms else float("inf")
        )


def _one(url: str, timeout: float) -> float | None:
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            response.read()
            return (time.perf_counter() - started) * 1000
    except (urllib.error.URLError, OSError):
        return None


def measure(
    url: str, requests: int = 20, concurrency: int = 4, timeout: float = 2.0
) -> LoadResult:
    if requests < 1 or concurrency < 1:
        raise ValueError("requests and concurrency must be positive")
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        outcomes = list(pool.map(lambda _: _one(url, timeout), range(requests)))
    latencies = tuple(item for item in outcomes if item is not None)
    return LoadResult(len(outcomes), len(outcomes) - len(latencies), latencies)


def evaluate(slo: Slo, result: LoadResult) -> tuple[bool, tuple[str, ...]]:
    reasons: list[str] = []
    if result.samples < slo.min_samples:
        reasons.append(f"only {result.samples} samples, need {slo.min_samples}")
    if result.error_rate > slo.max_error_rate:
        reasons.append(f"error rate {result.error_rate:.3f} above {slo.max_error_rate}")
    if result.percentile(95) > slo.p95_ms:
        reasons.append(f"p95 {result.percentile(95):.1f}ms above {slo.p95_ms}ms")
    return (not reasons, tuple(reasons))
