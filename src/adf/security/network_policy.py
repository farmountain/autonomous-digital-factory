"""Egress policy: default deny, https only, no link-local metadata endpoints.

Hosts are matched exactly or by dot-suffix (`*.example.com`). Private ranges are
denied unless explicitly listed, because an agent that can reach the metadata
service can usually reach cloud credentials.
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from urllib.parse import urlparse

METADATA_HOSTS = frozenset(
    {"169.254.169.254", "metadata.google.internal", "fd00:ec2::254"}
)


@dataclass(frozen=True)
class NetworkPolicy:
    allow: tuple[str, ...] = ()
    allow_http: bool = False
    allow_private: bool = False
    deny: tuple[str, ...] = ()

    def _host_allowed(self, host: str) -> bool:
        if host in self.deny:
            return False
        for entry in self.allow:
            if entry == host:
                return True
            if entry.startswith("*.") and host.endswith(entry[1:]):
                return True
        return False

    def check(self, url: str) -> dict:
        parsed = urlparse(url)
        scheme = parsed.scheme.lower()
        host = (parsed.hostname or "").lower()

        if not host:
            return {"allowed": False, "reason": "missing host"}
        if scheme not in {"https", "http"}:
            return {"allowed": False, "reason": f"scheme not allowed: {scheme}"}
        if scheme == "http" and not self.allow_http:
            return {"allowed": False, "reason": "plain http is not allowed"}
        if host in METADATA_HOSTS:
            return {"allowed": False, "reason": "cloud metadata endpoint blocked"}

        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None

        if address is not None and (
            address.is_private or address.is_loopback or address.is_link_local
        ):
            if not self.allow_private:
                return {
                    "allowed": False,
                    "reason": "private or loopback address blocked",
                }

        if not self._host_allowed(host):
            return {"allowed": False, "reason": f"host not allowlisted: {host}"}

        return {"allowed": True, "reason": "allowlisted"}
