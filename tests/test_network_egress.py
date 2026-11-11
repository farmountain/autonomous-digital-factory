"""Egress and secret-exposure controls (Week 5 Day 3)."""

import pytest

from adf.security.network_policy import NetworkPolicy
from adf.security.secret_scanner import SecretDetected, assert_clean, scan


def policy(**overrides):
    base = dict(
        allow=("api.deepseek.com", "*.githubusercontent.com"),
        allow_http=False,
        allow_private=False,
    )
    base.update(overrides)
    return NetworkPolicy(**base)


def test_allowlisted_https_host_passes():
    assert policy().check("https://api.deepseek.com/v1/chat")["allowed"] is True


def test_wildcard_suffix_allows_matching_hosts_only():
    assert policy().check("https://raw.githubusercontent.com/x")["allowed"] is True
    assert policy().check("https://evil-githubusercontent.com/x")["allowed"] is False


def test_unlisted_host_is_blocked():
    result = policy().check("https://exfiltrate.example.com/upload")

    assert result["allowed"] is False
    assert "not allowlisted" in result["reason"]


def test_plain_http_is_blocked_by_default():
    result = policy().check("http://api.deepseek.com/v1")

    assert result["allowed"] is False
    assert "http" in result["reason"]


def test_metadata_endpoint_is_blocked_even_if_private_allowed():
    result = policy(allow=("169.254.169.254",), allow_private=True).check(
        "https://169.254.169.254/latest/meta-data/"
    )

    assert result["allowed"] is False
    assert "metadata" in result["reason"]


def test_private_and_loopback_are_blocked_unless_explicitly_allowed():
    assert (
        policy(allow=("127.0.0.1",)).check("https://127.0.0.1:8080/")["allowed"]
        is False
    )
    assert (
        policy(allow=("127.0.0.1",), allow_private=True).check(
            "https://127.0.0.1:8080/"
        )["allowed"]
        is True
    )


def test_non_http_scheme_is_blocked():
    assert policy().check("file:///etc/passwd")["allowed"] is False


def test_secret_is_detected_and_blocked():
    text = "export OPENAI=sk-abcdefghijklmnop1234"

    findings = scan(text)
    assert findings and findings[0]["kind"] == "openai_key"
    with pytest.raises(SecretDetected):
        assert_clean(text)


def test_scanner_never_echoes_the_secret():
    text = "ghp_abcdefghijklmnopqrstuvwxyz0123456789"

    finding = scan(text)[0]

    assert "ghp_abcdefghijklmnopqrstuvwxyz0123456789" not in finding["match"]
    assert finding["match"].endswith("…")


@pytest.mark.parametrize(
    "text",
    [
        "-----BEGIN RSA PRIVATE KEY-----",
        "AKIAIOSFODNN7EXAMPLE",
        "password=hunter22",
        "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.abcdefghijk",
    ],
)
def test_secret_patterns(text):
    assert scan(text)


def test_clean_text_has_no_findings():
    assert_clean("plain operational log line without credentials")


def test_explicit_deny_wins_over_allowlist():
    result = policy(allow=("api.deepseek.com",), deny=("api.deepseek.com",)).check(
        "https://api.deepseek.com/v1"
    )

    assert result["allowed"] is False


def test_url_without_a_host_is_blocked():
    assert policy().check("https:///nohost")["allowed"] is False


def test_unsupported_scheme_with_a_host_is_blocked():
    result = policy().check("ftp://example.com/file")

    assert result["allowed"] is False
    assert "scheme" in result["reason"]
