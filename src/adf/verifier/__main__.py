"""Process entry point for the independent verifier (W4-V1, L1).

    echo '{"specification": {...}, "plan": {...}}' | python -m adf.verifier

Reads one JSON request from stdin, writes one JSON result to stdout. It touches
no database, no ledger and no control-plane state.
"""

from __future__ import annotations

import json
import sys

from adf.verifier.contract import VerifierRequest
from adf.verifier.independent import verify


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        request = VerifierRequest(**payload)
    except (json.JSONDecodeError, ValueError, TypeError) as error:
        print(json.dumps({"ok": False, "error": f"Invalid request: {error}"}))
        return 2

    result = verify(request)
    print(result.model_dump_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
