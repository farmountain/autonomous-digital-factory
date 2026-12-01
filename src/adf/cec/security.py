"""Adversarial static checks for CEC (W13-L10).

Deterministic pattern checks that must block a commit: hard-coded credentials,
dynamic execution, unsafe deserialisation, shell command construction, SQL string
concatenation and path traversal. These complement, not replace, real scanners.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum


class Severity(StrEnum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: Severity
    line: int
    evidence: str


RULES = (
    ("hardcoded-aws-key", Severity.CRITICAL, re.compile(r"AKIA[0-9A-Z]{16}")),
    (
        "private-key",
        Severity.CRITICAL,
        re.compile(r"BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY"),
    ),
    ("dynamic-exec", Severity.HIGH, re.compile(r"\beval\s*\(")),
    ("unsafe-pickle", Severity.HIGH, re.compile(r"pickle\.loads\s*\(")),
    ("shell-exec", Severity.HIGH, re.compile(r"os\.system\s*\(")),
    ("sql-concat", Severity.HIGH, re.compile(r"SELECT .*[\"']\s*\+")),
    ("path-traversal", Severity.MEDIUM, re.compile(r"\.\./")),
)


def scan_text(text: str) -> tuple[Finding, ...]:
    findings: list[Finding] = []
    for number, line in enumerate(text.splitlines(), start=1):
        for rule, severity, pattern in RULES:
            if pattern.search(line):
                findings.append(Finding(rule, severity, number, line.strip()[:120]))
    return tuple(findings)


def gate(findings: tuple[Finding, ...]) -> tuple[bool, tuple[str, ...]]:
    blocking = [
        finding
        for finding in findings
        if finding.severity in {Severity.CRITICAL, Severity.HIGH}
    ]
    if blocking:
        return False, tuple(f"{item.rule} at line {item.line}" for item in blocking)
    return True, ()
