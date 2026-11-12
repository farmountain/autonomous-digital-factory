"""S13-R3 v3.1 Phase A slice: content-addressed read-only runtime image (V3.1-4).

A manifest maps every pinned module path to its SHA-256. load() reads bytes from a
single open(O_RDONLY|O_NOFOLLOW) fd, hashes THOSE bytes, and refuses if they do not
match the manifest — so the hashed bytes are the bytes returned, closing the
hash/exec TOCTOU for the module-resolution path. The primary runtime control is a
read-only content-addressed image; this is the offline mechanism it exercises.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path


class ContentImage:
    def __init__(self, manifest: dict[str, str]) -> None:
        self.manifest = manifest

    def digest(self, data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    def load(self, root: Path, rel_path: str) -> bytes:
        expected = self.manifest.get(rel_path)
        if expected is None:
            raise FileNotFoundError(f"module not pinned in image manifest: {rel_path}")
        full = Path(root) / rel_path
        fd = os.open(full, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            with os.fdopen(fd, "rb") as fh:
                data = fh.read()  # single read; hash of THESE bytes below
        except Exception:
            os.close(fd)
            raise
        if self.digest(data) != expected:
            raise RuntimeError(
                f"fail-closed: image bytes do not match pinned hash for {rel_path}"
            )
        return data

    def image_manifest_is_pinned(self, trust_pin: str) -> bool:
        """The manifest itself must be pinned in the trust root (its own digest)."""
        return (
            self.digest(
                "\n".join(f"{k}={v}" for k, v in sorted(self.manifest.items())).encode()
            )
            == trust_pin
        )
