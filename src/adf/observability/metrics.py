"""Metric primitives with a cardinality guard.

Prometheus labels must not carry workflow, user, tenant or span identifiers:
one series per workflow exhausts storage and destabilises the scrape. The guard
rejects those keys at record time rather than trusting instrumentation
discipline.
"""

from __future__ import annotations

from dataclasses import dataclass, field

FORBIDDEN_LABELS = frozenset(
    {
        "workflow_id",
        "task_id",
        "execution_id",
        "tenant_id",
        "user_id",
        "trace_id",
        "span_id",
        "plan_digest",
        "agent_id",
    }
)


def _check_labels(labels: dict[str, str]) -> None:
    bad = sorted(set(labels) & FORBIDDEN_LABELS)
    if bad:
        raise ValueError(f"high-cardinality label(s) not allowed: {bad}")


def _format_le(labels: dict[str, str], le: str) -> str:
    body = ",".join(f'{key}="{value}"' for key, value in sorted(labels.items()))
    joined = f'{body},le="{le}"' if body else f'le="{le}"'
    return "{" + joined + "}"


def _format(labels: dict[str, str]) -> str:
    if not labels:
        return ""
    body = ",".join(f'{key}="{value}"' for key, value in sorted(labels.items()))
    return "{" + body + "}"


@dataclass
class Counter:
    name: str
    help: str = ""
    _values: dict[tuple, float] = field(default_factory=dict)

    def inc(self, amount: float = 1.0, **labels: str) -> None:
        if amount < 0:
            raise ValueError("counters cannot decrease.")
        _check_labels(labels)
        key = tuple(sorted(labels.items()))
        self._values[key] = self._values.get(key, 0.0) + amount

    def value(self, **labels: str) -> float:
        return self._values.get(tuple(sorted(labels.items())), 0.0)

    def render(self) -> list[str]:
        lines = [f"# HELP {self.name} {self.help}", f"# TYPE {self.name} counter"]
        for key, value in sorted(self._values.items()):
            lines.append(f"{self.name}{_format(dict(key))} {value:g}")
        return lines


@dataclass
class Gauge:
    name: str
    help: str = ""
    _values: dict[tuple, float] = field(default_factory=dict)

    def set(self, value: float, **labels: str) -> None:
        _check_labels(labels)
        self._values[tuple(sorted(labels.items()))] = float(value)

    def value(self, **labels: str) -> float | None:
        return self._values.get(tuple(sorted(labels.items())))

    def render(self) -> list[str]:
        lines = [f"# HELP {self.name} {self.help}", f"# TYPE {self.name} gauge"]
        for key, value in sorted(self._values.items()):
            lines.append(f"{self.name}{_format(dict(key))} {value:g}")
        return lines


@dataclass
class Histogram:
    name: str
    buckets: tuple[float, ...] = (0.005, 0.01, 0.05, 0.1, 0.5, 1.0, 5.0)
    help: str = ""
    _counts: dict[tuple, list[int]] = field(default_factory=dict)
    _sums: dict[tuple, float] = field(default_factory=dict)
    _totals: dict[tuple, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if tuple(sorted(self.buckets)) != self.buckets:
            raise ValueError("histogram buckets must be sorted.")
        if any(b <= 0 for b in self.buckets):
            raise ValueError("histogram buckets must be positive.")

    def observe(self, value: float, **labels: str) -> None:
        _check_labels(labels)
        key = tuple(sorted(labels.items()))
        counts = self._counts.setdefault(key, [0] * (len(self.buckets) + 1))
        for index, boundary in enumerate(self.buckets):
            if value <= boundary:
                counts[index] += 1
                break
        else:
            counts[-1] += 1
        self._sums[key] = self._sums.get(key, 0.0) + value
        self._totals[key] = self._totals.get(key, 0) + 1

    def render(self) -> list[str]:
        lines = [f"# HELP {self.name} {self.help}", f"# TYPE {self.name} histogram"]
        for key, counts in sorted(self._counts.items()):
            cumulative = 0
            for index, boundary in enumerate(self.buckets):
                cumulative += counts[index]
                label_text = _format_le(dict(key), f"{boundary:g}")
                lines.append(f"{self.name}_bucket{label_text} {cumulative}")
            cumulative += counts[-1]
            inf_labels = _format_le(dict(key), "+Inf")
            lines.append(f"{self.name}_bucket{inf_labels} {cumulative}")
            lines.append(f"{self.name}_sum{_format(dict(key))} {self._sums[key]:g}")
            lines.append(f"{self.name}_count{_format(dict(key))} {self._totals[key]}")
        return lines


@dataclass
class Registry:
    metrics: list = field(default_factory=list)

    def register(self, metric):
        self.metrics.append(metric)
        return metric

    def render(self) -> str:
        lines: list[str] = []
        for metric in self.metrics:
            lines.extend(metric.render())
        return "\n".join(lines) + "\n"
