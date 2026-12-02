#!/usr/bin/env python3
"""Run the ADF end-to-end scenario and write an evidence report."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adf.e2e.pipeline import run_scenario  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", default="")
    args = parser.parse_args()

    report = run_scenario()
    payload = {
        "recorded_at": datetime.now(UTC).isoformat(),
        **report.as_dict(),
    }
    if args.evidence:
        path = Path(args.evidence)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    for stage in report.stages:
        print(("PASS" if stage.passed else "FAIL"), stage.name, "|", stage.detail)
    print("E2E", "PASS" if report.passed else "FAIL")
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
