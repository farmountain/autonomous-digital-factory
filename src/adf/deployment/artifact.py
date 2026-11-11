"""Artifact identity: a release is a digest, not a branch or a tag."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class Artifact:
    files: dict[str, str]

    @classmethod
    def from_directory(
        cls, root: Path, include: tuple[str, ...] = (".py", ".yaml", ".json")
    ) -> Artifact:
        files = {}
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.suffix in include:
                files[str(path.relative_to(root))] = sha256_file(path)
        if not files:
            raise ValueError(f"no artefacts found under {root}")
        return cls(files)

    @property
    def digest(self) -> str:
        canonical = "\n".join(
            f"{name}:{files_hash}" for name, files_hash in sorted(self.files.items())
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def verify(self, root: Path) -> list[str]:
        """Return the list of files that are missing or modified."""

        problems = []
        for name, expected in sorted(self.files.items()):
            path = root / name
            if not path.exists():
                problems.append(f"missing: {name}")
            elif sha256_file(path) != expected:
                problems.append(f"modified: {name}")
        return problems


@dataclass(frozen=True)
class ReleaseCandidate:
    artifact_digest: str
    environment: str
    scope: str
    policy_version: str

    def __post_init__(self) -> None:
        if self.environment not in {"staging", "production"}:
            raise ValueError(f"unknown environment: {self.environment}")
        if not self.scope:
            raise ValueError("release scope is required.")
