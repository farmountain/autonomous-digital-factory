"""Verifier adapters.

`InProcessVerifier` is used by tests and by callers that already own a process.
`SubprocessVerifier` is the L1 isolation path: a separate interpreter, JSON on
stdin, JSON on stdout, no shared objects.
"""

from __future__ import annotations

import subprocess
import sys

from adf.verifier.contract import VerifierRequest, VerifierResult
from adf.verifier.independent import verify


class InProcessVerifier:
    def verify(
        self,
        specification: dict,
        plan: dict,
        plan_digest: str | None = None,
        spec_digest: str | None = None,
    ) -> VerifierResult:
        return verify(
            VerifierRequest(
                specification=specification,
                plan=plan,
                plan_digest=plan_digest,
                spec_digest=spec_digest,
            )
        )


class SubprocessVerifier:
    def __init__(self, python: str | None = None, timeout: float = 60.0) -> None:
        self.python = python or sys.executable
        self.timeout = timeout

    def verify(
        self,
        specification: dict,
        plan: dict,
        plan_digest: str | None = None,
        spec_digest: str | None = None,
    ) -> VerifierResult:
        request = VerifierRequest(
            specification=specification,
            plan=plan,
            plan_digest=plan_digest,
            spec_digest=spec_digest,
        )
        completed = subprocess.run(
            [self.python, "-m", "adf.verifier"],
            input=request.model_dump_json(),
            capture_output=True,
            text=True,
            timeout=self.timeout,
            check=False,
        )

        if completed.returncode != 0:
            raise RuntimeError(
                f"Verifier process failed ({completed.returncode}): "
                f"{completed.stdout[:200]}"
            )

        return VerifierResult.model_validate_json(completed.stdout)
