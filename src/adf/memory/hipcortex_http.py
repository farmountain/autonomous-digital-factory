"""HTTP adapter for a real HipCortex server (W6-G9).

Talks to the documented REST API: health, memory ingestion, actor-scoped query
and per-memory provenance. No in-process fake; a running HipCortex process is
required.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass


class HipCortexUnavailable(RuntimeError):
    pass


@dataclass
class HipCortexClient:
    base_url: str = "http://127.0.0.1:3030"
    timeout: float = 5.0

    def _call(self, method: str, path: str, payload: dict | None = None) -> dict:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(
            self.base_url + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8") or "{}")
        except (urllib.error.URLError, OSError) as error:
            raise HipCortexUnavailable(str(error)) from error

    def health(self) -> dict:
        return self._call("GET", "/health")

    def version(self) -> str:
        return str(self.health().get("version", "unknown"))

    def add_memory(
        self,
        *,
        actor: str,
        action: str,
        target: str,
        metadata: dict | None = None,
        source: str = "adf",
    ) -> dict:
        return self._call(
            "POST",
            "/memory/add",
            {
                "actor": actor,
                "action": action,
                "target": target,
                "metadata": metadata or {},
                "source": source,
                "record_type": "Temporal",
            },
        )

    def query(self, *, actor: str, limit: int = 10) -> list[dict]:
        query = urllib.parse.urlencode({"actor": actor, "limit": limit})
        result = self._call("GET", f"/memory/query?{query}")
        return list(result.get("records", result if isinstance(result, list) else []))

    def provenance(self, memory_id: str) -> dict:
        return (
            self._call("GET", "/memory/latest?limit=1")
            if not memory_id
            else self._call(
                "GET", f"/v1/memory/{urllib.parse.quote(memory_id)}/provenance"
            )
        )
