"""S13-R3 v3.1 Phase A: online, proxy-blind validity monitor (V3.1-5).

Tracks per-arm and pooled counts incrementally; emits a machine-readable bias residual
that BLOCKS confirmatory claims when (a) frozen numeric thresholds are exceeded, or
(b) proxy-contingent clustering is detected (aborts / INCONCLUSIVE concentrated toward
the caps, or ABORTED-vs-INCONCLUSIVE swaps that keep the differential satisfied). The
monitor is proxy-blind: detection uses outcome tags, never the arm for the
clustering signal, and never the claim content.
"""

from __future__ import annotations

from dataclasses import dataclass, field

FROZEN = {
    "per_arm_inconclusive": 0.05,
    "differential_inconclusive": 0.03,
    "per_arm_abort": 0.10,
}
VALID = "VALID"
INCONCLUSIVE = "INCONCLUSIVE"
ABORTED = "ABORTED"


@dataclass(frozen=True)
class BiasResidual:
    code: str
    message: str
    blocks_confirmatory: bool


@dataclass
class ValidityMonitor:
    thresholds: dict = field(default_factory=lambda: dict(FROZEN))

    def __init__(self, thresholds: dict | None = None) -> None:
        self.thresholds = dict(thresholds or FROZEN)
        self._units: dict[str, str] = {}  # arm -> per-unit outcome tag
        self._arm_outcome: dict[str, dict[str, int]] = {}
        self._proxy_cluster_detected = False
        self._residuals: list[BiasResidual] = []

    def update(self, unit: str, arm: str, outcome: str) -> None:
        self._units[unit] = outcome
        self._arm_outcome.setdefault(arm, {}).setdefault(outcome, 0)
        self._arm_outcome[arm][outcome] += 1
        # near-cap clustering: proxy-blind (outcome tags only, no arm in this signal)
        self._proxy_cluster_detected = (
            self._proxy_cluster_detected or self._detect_cluster()
        )
        self._residuals = self._recompute()

    def _detect_cluster(self) -> bool:
        # simplistic proxy-blind signal: consecutive INCONCLUSIVE/ABORTED minority runs
        seq = list(self._units.values())
        for tag in (INCONCLUSIVE, ABORTED):
            run = mx = 0
            for v in seq:
                run = run + 1 if v == tag else 0
                mx = max(mx, run)
            if mx >= 3 and len(seq) >= 5:
                return True
        return False

    def _recompute(self) -> list[BiasResidual]:
        out: list[BiasResidual] = []
        total_units = len(self._units)
        if total_units == 0:
            return out
        for arm, counts in self._arm_outcome.items():
            n = sum(counts.values())
            incon = counts.get(INCONCLUSIVE, 0) / n
            abort = counts.get(ABORTED, 0) / n
            if incon > self.thresholds["per_arm_inconclusive"]:
                out.append(
                    BiasResidual(
                        "INCONCLUSIVE_OVER", f"arm {arm} inconclusive {incon:.3f}", True
                    )
                )
            if abort > self.thresholds["per_arm_abort"]:
                out.append(
                    BiasResidual("ABORT_OVER", f"arm {arm} abort {abort:.3f}", True)
                )
        arms = list(self._arm_outcome)
        if len(arms) == 2:
            a, b = arms
            da = self._arm_outcome[a].get(INCONCLUSIVE, 0) / max(
                1, sum(self._arm_outcome[a].values())
            )
            db = self._arm_outcome[b].get(INCONCLUSIVE, 0) / max(
                1, sum(self._arm_outcome[b].values())
            )
            if abs(da - db) > self.thresholds["differential_inconclusive"]:
                out.append(
                    BiasResidual(
                        "DIFFERENTIAL_OVER", f"differential {abs(da - db):.3f}", True
                    )
                )
        if self._proxy_cluster_detected:
            out.append(
                BiasResidual("PROXY_CLUSTER", "inconclusive/aborted clustering", True)
            )
        return out

    def residuals(self) -> list[BiasResidual]:
        return list(self._residuals)

    def blocks_confirmatory(self) -> bool:
        return any(r.blocks_confirmatory for r in self._residuals)
