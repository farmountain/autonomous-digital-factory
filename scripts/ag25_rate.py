#!/usr/bin/env python3
"""AG-25: two blind model raters score 20 ADF-50 plans; kappa and gap."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adf.cec.live import ClaudeCodeClient  # noqa: E402
from adf.evaluation.benchmark import build_adf50  # noqa: E402

RUBRIC = (
    "Score each plan 1-5 on: feasibility, completeness, dependency correctness, "
    "criterion coverage. Accept only if every dimension is >= 4. Return JSON only: "
    '{"ratings":[{"task_id":"...","feasibility":1,"completeness":1,'
    '"dependency_correctness":1,"criterion_coverage":1}]}'
)


def extract(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON")
    return json.loads(text[start : end + 1])


def rate(model: str | None, anthropic: bool, sample: list[dict]) -> dict[str, bool]:
    client = ClaudeCodeClient(
        allowed_tools="", timeout=180, anthropic=anthropic, model=model
    )
    payload = [
        {
            "task_id": item["task_id"],
            "goal": item.get("goal", ""),
            "criteria": item.get("acceptance_criteria", []),
            "plan": item["response"],
        }
        for item in sample
    ]
    prompt = RUBRIC + "\nPlans:\n" + json.dumps(payload)
    session = client.run(prompt, Path.cwd(), max_turns=1)
    data = extract(session.text)
    out = {}
    for row in data.get("ratings", []):
        scores = [
            row.get("feasibility", 0),
            row.get("completeness", 0),
            row.get("dependency_correctness", 0),
            row.get("criterion_coverage", 0),
        ]
        out[str(row.get("task_id"))] = all(int(score) >= 4 for score in scores)
    return out


def kappa(a: dict[str, bool], b: dict[str, bool]) -> tuple[float, float]:
    keys = sorted(set(a) & set(b))
    if not keys:
        return 0.0, 0.0
    agree = sum(1 for key in keys if a[key] == b[key]) / len(keys)
    pa = sum(1 for key in keys if a[key]) / len(keys)
    pb = sum(1 for key in keys if b[key]) / len(keys)
    expected = pa * pb + (1 - pa) * (1 - pb)
    value = (agree - expected) / (1 - expected) if expected < 1 else 1.0
    return agree, value


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", default="evidence/acceptance/ag25-ratings.json")
    parser.add_argument("--sample", type=int, default=20)
    args = parser.parse_args()
    source = json.loads(Path("evidence/claude-code/ag03-adf50.json").read_text())
    records = [record for record in source["records"] if record.get("response")]
    sample = records[: args.sample]
    catalogue = {task.task_id: task for task in build_adf50().tasks}
    for item in sample:
        task = catalogue[item["task_id"]]
        item["goal"] = task.goal
        item["acceptance_criteria"] = list(task.acceptance_criteria)

    first = rate(None, False, sample)
    second = rate("claude-sonnet-4-5-20250929", True, sample)
    structural = {item["task_id"]: bool(item.get("accepted")) for item in sample}
    agreement, value = kappa(first, second)
    report = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "sample": len(sample),
        "raters": ["deepseek-flash", "claude-sonnet-4-5-20250929"],
        "note": "model raters, not human; no inter-human kappa",
        "agreement": round(agreement, 3),
        "cohens_kappa": round(value, 3),
        "rater_a": first,
        "rater_b": second,
        "structural": structural,
        "semantic_acceptance": {
            key: bool(first.get(key) and second.get(key)) for key in structural
        },
        "gap": {
            "structural_accept": sum(structural.values()),
            "semantic_accept_both": sum(
                1 for key in structural if first.get(key) and second.get(key)
            ),
        },
    }
    Path(args.evidence).parent.mkdir(parents=True, exist_ok=True)
    Path(args.evidence).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("agreement", "cohens_kappa", "gap")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
