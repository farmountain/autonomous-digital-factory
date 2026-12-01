"""Software bill of materials and artifact provenance (CF-02).

The SBOM is generated from the installed environment using CycloneDX 1.5
semantics. Each component digest is derived from the hashes in its RECORD, so a
changed distribution changes the SBOM. Artifact provenance is a sha256 over the
built artifact, not over the source tree.
"""

from __future__ import annotations

import base64
import hashlib
import json
import platform
from importlib.metadata import distributions
from pathlib import Path


def _record_digest(dist) -> str:
    entries: list[str] = []
    for file in dist.files or []:
        if file.hash is None:
            continue
        entries.append(f"{file}:{file.hash.mode}:{file.hash.value}")
    material = "\n".join(sorted(entries)).encode("utf-8")
    return hashlib.sha256(material).hexdigest()


def distribution_inventory() -> list[dict]:
    components: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for dist in distributions():
        name = dist.metadata["Name"] or "unknown"
        version = dist.version or "0"
        key = (name.lower(), version)
        if key in seen:
            continue
        seen.add(key)
        digest = _record_digest(dist)
        components.append(
            {
                "type": "library",
                "name": name,
                "version": version,
                "purl": f"pkg:pypi/{name.lower().replace('_', '-')}@{version}",
                "hashes": [
                    {"alg": "SHA-256", "content": digest},
                ],
            }
        )
    return sorted(components, key=lambda item: (item["name"].lower(), item["version"]))


def cyclonedx_sbom() -> dict:
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "metadata": {
            "component": {
                "type": "application",
                "name": "autonomous-digital-factory",
                "version": _project_version(),
            },
            "tools": [{"name": "adf-sbom", "version": "1.0.0"}],
            "properties": [{"name": "platform", "value": platform.platform()}],
        },
        "components": distribution_inventory(),
    }


def _project_version() -> str:
    for dist in distributions():
        if (dist.metadata["Name"] or "").lower() in {
            "autonomous-digital-factory",
            "adf",
        }:
            return dist.version or "0.0.0"
    return "0.0.0"


def write_sbom(path: Path) -> dict:
    bom = cyclonedx_sbom()
    path.write_text(json.dumps(bom, indent=2, sort_keys=True), encoding="utf-8")
    return bom


def artifact_provenance(path: Path) -> dict:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return {
        "artifact": path.name,
        "sha256": digest,
        "size": path.stat().st_size,
        "algorithm": "sha256",
    }


def record_hash(value: str) -> str:
    return base64.b64encode(hashlib.sha256(value.encode()).digest()).decode()
