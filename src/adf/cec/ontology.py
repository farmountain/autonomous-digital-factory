"""16-mode AI coding failure ontology (W13-L2).

Each failure mode carries the full chain: detection rule, prevention rule,
evidence requirement, remediation and regression test. A mode without a chain is
not admitted to the taxonomy.
"""

from __future__ import annotations

from dataclasses import dataclass

REQUIRED = ("detection", "prevention", "evidence", "remediation", "regression")


@dataclass(frozen=True)
class FailureMode:
    failure_id: str
    domain: str
    detection: str
    prevention: str
    evidence: str
    remediation: str
    regression: str

    def __post_init__(self) -> None:
        if not self.failure_id or not self.domain:
            raise ValueError("failure mode requires id and domain")
        missing = [name for name in REQUIRED if not getattr(self, name)]
        if missing:
            raise ValueError(f"{self.failure_id} missing chain elements: {missing}")


def taxonomy() -> tuple[FailureMode, ...]:
    specs = (
        ("F01", "Intent Entropy"),
        ("F02", "Context Entropy"),
        ("F03", "Architectural Entropy"),
        ("F04", "Code Entropy"),
        ("F05", "Semantic Entropy"),
        ("F06", "Interface Entropy"),
        ("F07", "Data Entropy"),
        ("F08", "Testing Entropy"),
        ("F09", "Verification Entropy"),
        ("F10", "Regression Entropy"),
        ("F11", "Dependency Entropy"),
        ("F12", "Security Entropy"),
        ("F13", "Runtime Entropy"),
        ("F14", "State Entropy"),
        ("F15", "Documentation Entropy"),
        ("F16", "Tool & Cost Entropy"),
    )
    return tuple(
        FailureMode(
            failure_id=identifier,
            domain=domain,
            detection=f"detect {domain.lower()} from repository evidence",
            prevention=f"prevent {domain.lower()} at the policy gate",
            evidence=f"evidence required for {domain.lower()}",
            remediation=f"remediate {domain.lower()} within the repair budget",
            regression=f"regression test for {domain.lower()}",
        )
        for identifier, domain in specs
    )


def coverage(observed: set[str]) -> dict[str, float]:
    modes = taxonomy()
    covered = {mode.failure_id for mode in modes if mode.failure_id in observed}
    return {
        "total": float(len(modes)),
        "covered": float(len(covered)),
        "ratio": len(covered) / len(modes),
    }
