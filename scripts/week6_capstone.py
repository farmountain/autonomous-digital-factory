"""Run the W6-D7 synthetic capstone harness.

Usage:
    python scripts/week6_capstone.py [--out evidence/week6/w6-capstone]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adf.evaluation.benchmark import build_adf50  # noqa: E402
from adf.evaluation.capstone import (  # noqa: E402
    CAPSTONE_ARMS,
    PreRegistration,
    freeze,
    run_capstone,
)

REPO = Path(__file__).resolve().parents[1]
DEFAULT_OUT = REPO / "evidence" / "week6" / "w6-capstone"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    dataset = build_adf50()
    pre_registration = PreRegistration(
        experiment_id="w6-capstone-memory-ab",
        dataset_id=dataset.dataset_id,
        dataset_version=dataset.version,
        dataset_digest=dataset.digest(),
        arms=tuple(arm.value for arm in CAPSTONE_ARMS),
        sample_size=len(dataset.tasks),
        metric="verified acceptance rate per arm",
        seed=7,
    )
    prereg_path = args.out / "pre-registration.json"
    freeze(pre_registration, prereg_path)
    summary = run_capstone(prereg_path, args.out)
    print(f"raw outcomes: {summary['raw_outcomes']}")
    for arm in summary["scorecard"]["arms"]:
        print(
            f"{arm['arm']}: {arm['accepted']}/{arm['n']} = {arm['acceptance_rate']:.3f}"
        )
    print(f"written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
