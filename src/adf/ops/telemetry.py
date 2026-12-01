"""OTLP/HTTP trace exporter (CF-03).

Emits OpenTelemetry spans as OTLP JSON to a collector endpoint. This is the
production exporter path (protocol and payload shape), verified against a real
opentelemetry-collector-contrib process.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass
class OtlpHttpExporter:
    endpoint: str = "http://127.0.0.1:4318"
    service_name: str = "adf"
    timeout: float = 5.0

    def _span(self, name: str, attributes: dict | None, start_ns: int) -> dict:
        now = time.time_ns()
        return {
            "traceId": os.urandom(16).hex(),
            "spanId": os.urandom(8).hex(),
            "name": name,
            "kind": 1,
            "startTimeUnixNano": str(start_ns),
            "endTimeUnixNano": str(now),
            "attributes": [
                {"key": key, "value": {"stringValue": str(value)}}
                for key, value in (attributes or {}).items()
            ],
        }

    def emit(self, name: str, attributes: dict | None = None) -> bool:
        payload = {
            "resourceSpans": [
                {
                    "resource": {
                        "attributes": [
                            {
                                "key": "service.name",
                                "value": {"stringValue": self.service_name},
                            }
                        ]
                    },
                    "scopeSpans": [
                        {
                            "scope": {"name": "adf.ops.telemetry", "version": "1.0.0"},
                            "spans": [self._span(name, attributes, time.time_ns())],
                        }
                    ],
                }
            ]
        }
        request = urllib.request.Request(
            self.endpoint + "/v1/traces",
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response.status == 200
        except (urllib.error.URLError, OSError):
            return False
