"""W13-L10 — adversarial static checks and gate."""

from __future__ import annotations

from adf.cec.security import Severity, gate, scan_text


def test_clean_text_passes_the_gate():
    findings = scan_text("def add(a, b):\n    return a + b\n")
    assert findings == ()
    assert gate(findings) == (True, ())


def test_hardcoded_key_and_private_key_are_critical():
    text = 'KEY = "AKIAABCDEFGHIJKLMNOP"\n"""BEGIN RSA PRIVATE KEY"""\n'
    findings = scan_text(text)
    assert {item.severity for item in findings} == {Severity.CRITICAL}
    allowed, reasons = gate(findings)
    assert allowed is False
    assert any("hardcoded-aws-key" in reason for reason in reasons)


def test_dynamic_execution_and_sql_concat_block():
    text = 'eval(user_input)\nquery = "SELECT * FROM t WHERE id=" + user_id\n'
    allowed, reasons = gate(scan_text(text))
    assert allowed is False
    assert any("dynamic-exec" in reason for reason in reasons)
    assert any("sql-concat" in reason for reason in reasons)


def test_negative_path_traversal_is_medium_and_does_not_block_alone():
    findings = scan_text("open('../../etc/passwd')\n")
    assert findings[0].severity is Severity.MEDIUM
    assert gate(findings) == (True, ())
