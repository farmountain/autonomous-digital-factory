"""W6-D7 capstone harness: pre-registered memory A/B experiment.

This harness is SYNTHETIC. It proves the experiment contract — pre-registration
frozen before the run, fixed denominator, raw outcomes retained, scorecard with
sample size and interval, honest NOT TESTED labels — not that memory improves a
live planner. A live run needs its own authorization.

The runner is deterministic (seeded) so the evidence is reproducible. Costs are
None: no provider was called, and absent cost is never reported as zero.
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from adf.evaluation.benchmark import (
    Arm,
    BenchmarkTask,
    TaskOutcome,
    build_adf50,
    run_benchmark,
)

CAPSTONE_ARMS = (Arm.NO_PLAN, Arm.FREEFORM_PLAN)
EVIDENCE_CLASS = "synthetic"


@dataclass(frozen=True)
class PreRegistration:
    experiment_id: str
    dataset_id: str
    dataset_version: str
    dataset_digest: str
    arms: tuple[str, ...]
    sample_size: int
    metric: str
    seed: int

    def as_dict(self) -> dict:
        return {
            "experiment_id": self.experiment_id,
            "dataset_id": self.dataset_id,
            "dataset_version": self.dataset_version,
            "dataset_digest": self.dataset_digest,
            "arms": list(self.arms),
            "sample_size": self.sample_size,
            "metric": self.metric,
            "seed": self.seed,
            "evidence_class": EVIDENCE_CLASS,
        }


def _digest(payload: dict) -> str:
    material = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def freeze(prereg: PreRegistration, path: Path) -> dict:
    body = prereg.as_dict()
    body["digest"] = _digest(prereg.as_dict())
    body["frozen_at"] = datetime.now(UTC).isoformat()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return body


def load_and_verify(path: Path) -> dict:
    body = json.loads(path.read_text(encoding="utf-8"))
    claimed = body.pop("digest", "")
    body.pop("frozen_at", None)
    if claimed != _digest(body):
        raise ValueError("pre-registration digest mismatch; refusing to run")
    body["digest"] = claimed
    return body


def _accept(task: BenchmarkTask, arm: Arm, rng: random.Random) -> bool:
    difficulty_penalty = 0.08 * task.difficulty
    arm_bonus = 0.12 if arm is Arm.FREEFORM_PLAN else 0.0
    probability = min(0.95, max(0.05, 0.75 - difficulty_penalty + arm_bonus))
    return rng.random() < probability


def run_capstone(pre_registration: Path, out_dir: Path) -> dict:
    prereg = load_and_verify(pre_registration)
    dataset = build_adf50()
    if prereg["dataset_digest"] != dataset.digest():
        raise ValueError("dataset changed after pre-registration; refusing to run")

    rng = random.Random(prereg["seed"])
    raw: list[dict] = []
    arms = tuple(Arm(name) for name in prereg["arms"])

    def runner(task: BenchmarkTask, arm: Arm) -> TaskOutcome:
        accepted = _accept(task, arm, rng)
        raw.append(
            {
                "task_id": task.task_id,
                "category": task.category,
                "arm": arm.value,
                "accepted": accepted,
                "cost_usd": None,
            }
        )
        return TaskOutcome(task_id=task.task_id, accepted=accepted, cost_usd=None)

    scorecard = run_benchmark(dataset, runner, arms=arms)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "raw.json").write_text(
        json.dumps(raw, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    summary = {
        "evidence_class": EVIDENCE_CLASS,
        "pre_registration_digest": prereg["digest"],
        "dataset_digest": dataset.digest(),
        "raw_outcomes": len(raw),
        "expected_outcomes": len(dataset.tasks) * len(arms),
        "scorecard": scorecard.as_dict(),
        "not_tested": [
            "live planner execution",
            "real HipCortex retrieval",
            "provider cost or latency",
        ],
        "claims": "synthetic harness evidence only; no improvement claim",
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (out_dir / "report.md").write_text(_report(summary), encoding="utf-8")
    return summary


def _report(summary: dict) -> str:
    arms = summary["scorecard"]["arms"]
    lines = [
        "# Week 6 capstone — memory A/B harness (SYNTHETIC)",
        "",
        f"Evidence class: {summary['evidence_class']}",
        f"Pre-registration digest: {summary['pre_registration_digest']}",
        f"Dataset digest: {summary['dataset_digest']}",
        f"Raw outcomes: {summary['raw_outcomes']} / {summary['expected_outcomes']}",
        "",
        "| arm | n | accepted | rate | 95% Wilson |",
        "|---|---|---|---|---|",
    ]
    for arm in arms:
        low, high = arm["wilson_95"]
        lines.append(
            f"| {arm['arm']} | {arm['n']} | {arm['accepted']} | "
            f"{arm['acceptance_rate']:.3f} | [{low:.3f}, {high:.3f}] |"
        )
    lines += [
        "",
        "## Not tested",
        *[f"- {item}" for item in summary["not_tested"]],
        "",
        f"Claim ceiling: {summary['claims']}",
        "",
    ]
    return "\n".join(lines)
