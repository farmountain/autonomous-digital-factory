"""Gap closure — CF-02 SBOM, artifact provenance, executed canary/rollback."""

from __future__ import annotations

import hashlib
import socket
from pathlib import Path

from adf.ops.release import CanaryRelease, LocalService, ReleaseStatus, probe
from adf.ops.sbom import artifact_provenance, cyclonedx_sbom, write_sbom


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def service(tmp_path: Path, name: str, body: str) -> LocalService:
    root = tmp_path / name
    root.mkdir()
    (root / "index.html").write_text(body, encoding="utf-8")
    return LocalService(name=name, root=root, port=free_port())


def test_sbom_is_complete_and_stable(tmp_path: Path):
    bom = cyclonedx_sbom()
    assert bom["bomFormat"] == "CycloneDX" and bom["specVersion"] == "1.5"
    components = bom["components"]
    assert len(components) > 20
    purls = [component["purl"] for component in components]
    assert len(purls) == len(set(purls))
    assert all(len(component["hashes"][0]["content"]) == 64 for component in components)

    target = tmp_path / "sbom.json"
    write_sbom(target)
    import json

    written = json.loads(target.read_text(encoding="utf-8"))
    assert len(written["components"]) == len(components)


def test_artifact_provenance_binds_the_bytes(tmp_path: Path):
    artifact = tmp_path / "artifact.whl"
    artifact.write_bytes(b"payload-v1")
    first = artifact_provenance(artifact)
    assert first["sha256"] == hashlib.sha256(b"payload-v1").hexdigest()
    artifact.write_bytes(b"payload-v2")
    assert artifact_provenance(artifact)["sha256"] != first["sha256"]


def test_canary_promotes_a_healthy_candidate(tmp_path: Path):
    baseline = service(tmp_path, "v1", "version-1")
    candidate = service(tmp_path, "v2", "version-2")
    baseline.start()
    candidate.start()
    try:
        assert probe(baseline.url)[0] and probe(candidate.url)[0]
        release = CanaryRelease(
            primary=baseline.url, candidate=candidate.url, samples=3
        )
        status, detail = release.evaluate()
        assert status is ReleaseStatus.PROMOTED
        assert detail["failure_rate"] == 0
        assert release.events[-1]["event"] == "promote"
    finally:
        baseline.stop()
        candidate.stop()


def test_negative_failed_candidate_rolls_back_and_primary_stays_up(tmp_path: Path):
    baseline = service(tmp_path, "v1", "version-1")
    candidate = service(tmp_path, "v2", "version-2")
    baseline.start()
    candidate.start()
    try:
        release = CanaryRelease(
            primary=baseline.url, candidate=candidate.url, samples=2
        )
        candidate.stop()
        status, detail = release.evaluate()
        assert status is ReleaseStatus.ROLLED_BACK
        assert detail["failure_rate"] == 1.0
        assert release.events[-1]["event"] == "rollback"
        assert probe(baseline.url) == (True, "version-1")
    finally:
        baseline.stop()
