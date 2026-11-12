"""Freeze the W6-S13 experiment pre-registration artifact with an embedded digest.

Reproduces the documented design. Run BEFORE any live call; the frozen artifact is
committed. A live run must later load_and_verify() it and refuse to start if it is
missing or modified.
"""

from __future__ import annotations

from pathlib import Path

from adf.evaluation.preregistration import freeze

S13 = Path("evidence/week6/s13")

DOCUMENT = {
    "objective": (
        "Does dependency-explicit prompting improve (a) planner output quality, "
        "(b) compatibility with the downstream extraction parser, or (b) both?"
    ),
    "axes": [
        "planner_quality_raw_output",
        "parser_compatibility",
        "downstream_validity_normalized_plan",
    ],
    "arms": {
        "baseline": "original planner prompt; frozen spec; identical model/settings",
        "candidate": "dependency-explicit prompt; same frozen spec; identical model/settings",  # noqa: E501
    },
    "controls": {
        "task_specification": "frozen and identical across arms",
        "model_provider": "identical",
        "temperature_and_inference": "identical",
        "planner_harness_version": "recorded and frozen",
        "execution_budget": "identical",
        "run_ordering": "counterbalanced across arms",
        "raw_output": "persisted before parsing; digest-verified",
        "parser_versions": "independently identified (legacy, hardened)",
        "validation": "independent of prompt arm",
        "failed_runs": "retained, never silently discarded",
    },
    "sample_design": {
        "distinct_provenance_specs": 5,
        "repetitions_per_arm_per_spec": 3,
        "total_live_calls": 30,
        "statistical_scope": (
            "exploratory diagnostic sample, not a powered confirmatory trial; "
            "independent reviewer approves final sample size and stopping rationale"
        ),
        "no_auto_expansion": True,
    },
    "stopping_rationale": (
        "stop an arm/spec early only on budget or cost-cap breach; do not expand "
        "automatically if results are unfavorable"
    ),
    "acceptance_gates": {
        "S13-G1": "pre-registration committed before any live call",
        "S13-G2": "raw-output capture implemented and tested",
        "S13-G3": "raw artifacts immutable and digest-verifiable",
        "S13-G4": "parser diagnosis reproducible offline",
        "S13-G5": "planner quality assessed separately from parser compatibility",
        "S13-G6": "baseline/candidate pairing and fixed denominators verified",
        "S13-G7": "costs reconciled per run",
        "S13-G8": "independent review completed before execution",
        "S13-G9": "negative and inconclusive evidence retained",
    },
    "success_does_not_authorize_candidate_replacement": True,
    "raw_artifact_fields": [
        "experiment_and_run_id",
        "arm_and_spec_digest",
        "model_provider_and_inference_config",
        "exact_raw_output_bytes",
        "sha256_digest",
        "timestamp_and_execution_metadata",
        "parser_version_and_extraction_result",
        "normalized_plan_digest_if_available",
        "validation_outcome_and_issue_codes",
    ],
    "gates": {
        "S13-G2": "implemented and tested",
        "S13-G3": "immutable + digest-verified",
        "S13-G4": "offline reproducible",
        "S13-G5": "separate axes",
        "S13-G7": "per-run reconciled",
    },
    "gates_pending_review": ["S13-G1(review)", "S13-G8"],
}


def main() -> int:
    S13.mkdir(parents=True, exist_ok=True)
    path = S13 / "pre-registration.json"
    freeze(DOCUMENT, path)
    print(f"frozen pre-registration -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
