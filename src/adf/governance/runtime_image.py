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


# ---------------------------------------------------------------------------
# Slice 2B: content-addressed image as the PRIMARY runtime (V3.1-4).
#
# The runner executes from a read-only content-addressed image. `ImmutableRuntime`
# refuses to start when any supplementary content (sitecustomize, .pth, wrapper,
# unexpected native library) is present on the runtime root but NOT pinned in the
# image manifest, then loads+executes the entrypoint through the hash-or-exec
# single-FD path so the executed bytes are the hashed bytes. The /proc/maps check
# is a SUPPLEMENTARY detector, never the primary control.
# ---------------------------------------------------------------------------

_UNEXPECTED_SUFFIXES = (".so", ".pth")
_UNEXPECTED_NAMES = frozenset({"sitecustomize.py", "usercustomize.py", "wrapper"})


class SupplementaryContentFound(RuntimeError):
    """A supplementary file present on the runtime root is not pinned."""


class ImmutableRuntime:
    """Execute a primary runtime from a pinned content-addressed image.

    Refuses start (RuntimeError) when any supplementary file on the runtime root
    is not pinned in the image manifest, treating it as a substituted wrapper /
    injected sitecustomize / unexpected native library. Only then does it load
    the entrypoint bytes via ContentImage.load (executed == hashed) and exec them.
    """

    def __init__(
        self,
        image: ContentImage,
        *,
        trust_pin: str,
        entrypoint: str,
        root: str | Path | None = None,
    ) -> None:
        if not image.image_manifest_is_pinned(trust_pin):
            raise RuntimeError(
                "fail-closed: image manifest is not pinned in the trust root"
            )
        self.image = image
        self.entrypoint = entrypoint
        self.root = Path(root) if root is not None else None

    def supplementary_unpinned(self, root: str | Path | None = None) -> list[str]:
        """Unpinned supplementary files on the runtime root (empty == safe to start).

        Scans for sitecustomize/user-site/pth/.so/wrapper not present in the image
        manifest: the content-addressed image is authoritative, so anything else on
        the exec search path is a substituted wrapper or injected module.
        """
        base = Path(root) if root is not None else self.root
        if base is None:
            return []
        unexpected: list[str] = []
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            rel = str(path.relative_to(base))
            if rel in self.image.manifest:
                continue  # pinned: legitimate image content
            name = path.name
            if name in _UNEXPECTED_NAMES or name.endswith(_UNEXPECTED_SUFFIXES):
                unexpected.append(rel)
        return unexpected

    def run(self, root: str | Path | None = None) -> dict:
        """Refuse on unexpected supplementary content, then execute the entrypoint.

        Returns {"entrypoint": self.entrypoint, "executed": True}. Raises
        SupplementaryContentFound (a RuntimeError) before any code executes.
        """
        base = Path(root) if root is not None else self.root
        if base is None:
            raise ValueError("runtime root is required to run")
        unexpected = self.supplementary_unpinned(base)
        if unexpected:
            raise SupplementaryContentFound(
                "fail-closed: unexpected unpinned content refused at start: "
                + ", ".join(unexpected)
            )
        payload = self.image.load(base, self.entrypoint)  # hash-or-exec
        # exec the exact hashed bytes; executed == hashed by ContentImage.load
        namespace: dict = {"__name__": "__adf_runtime__"}
        exec(payload, namespace)
        return {
            "entrypoint": self.entrypoint,
            "executed": True,
            "result": namespace.get("_adf_runtime_result", None),
        }

    def maps_supplementary(self) -> list[str]:
        """SUPPLEMENTARY /proc/maps detector: mapped native libs not in the image.

        Never the primary control; reported alongside the primary image check.
        """
        mapped: list[str] = []
        try:
            maps = Path("/proc/self/maps").read_text()
        except OSError:
            return mapped
        for line in maps.splitlines():
            if ".so" not in line:
                continue
            fields = line.split()
            if fields and fields[-1].startswith("/"):
                mapped.append(fields[-1])
        return sorted(p for p in dict.fromkeys(mapped) if p not in self.image.manifest)
