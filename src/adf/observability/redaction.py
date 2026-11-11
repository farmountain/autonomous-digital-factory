"""Telemetry redaction: nothing secret leaves the process.

Two layers: attribute redaction (reuses the reliability key set, so there is one
definition of "secret-bearing key") and pattern scanning for credentials that
arrive inside free text — the case a key-based redactor cannot see.
"""

from __future__ import annotations

import re

from adf.reliability.events import REDACTED, SECRET_KEYS, redact

SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-]{12,}"),
    re.compile(r"(?i)password\s*[=:]\s*\S+"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
)


def redact_attributes(attributes: dict) -> dict:
    return redact(attributes)


def scrub_text(text: str, replacement: str = REDACTED) -> str:
    cleaned = text
    for pattern in SECRET_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


def contains_secret(text: str) -> bool:
    return any(pattern.search(text) for pattern in SECRET_PATTERNS)


def redact_event(event: dict) -> dict:
    """Redact keys, then scrub string values, including nested structures."""

    def walk(value):
        if isinstance(value, str):
            return scrub_text(value)
        if isinstance(value, dict):
            return {
                key: (REDACTED if key.lower() in SECRET_KEYS else walk(item))
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [walk(item) for item in value]
        return value

    return {key: walk(value) for key, value in redact(event).items()}
