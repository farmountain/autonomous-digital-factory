"""Secret detection for outbound text and tool arguments.

Detection is evidence, not prevention by itself: callers must block on a finding.
The patterns intentionally overlap with the observability redactor so a secret
that would be scrubbed from a log is also refused at a tool boundary.
"""

from __future__ import annotations

import re

PATTERNS = {
    "openai_key": re.compile(r"sk-[A-Za-z0-9]{16,}"),
    "github_token": re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    "aws_access_key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "private_key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "jwt": re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    "generic_assignment": re.compile(r"(?i)(password|secret|token)\s*[=:]\s*\S{6,}"),
}


class SecretDetected(RuntimeError):
    def __init__(self, findings: list[dict]) -> None:
        self.findings = findings
        super().__init__(
            f"secret-like content detected: {[f['kind'] for f in findings]}"
        )


def scan(text: str) -> list[dict]:
    findings: list[dict] = []
    for kind, pattern in PATTERNS.items():
        for match in pattern.finditer(text):
            findings.append(
                {
                    "kind": kind,
                    "match": match.group(0)[:4] + "…",  # never echo the secret
                    "span": match.span(),
                }
            )
    return findings


def assert_clean(text: str) -> None:
    findings = scan(text)
    if findings:
        raise SecretDetected(findings)
