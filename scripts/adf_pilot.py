#!/usr/bin/env python3
"""Run one pilot task through ADF + Claude Code and record pilot evidence.

Inputs: a task spec YAML (id, title, requirement, allowed_paths, acceptance,
budget, context, interface, rules). The ADF controller drives Claude Code, then
runs the acceptance commands itself. Scope and cost are post-gates: a task can
only be reported as pilot-passed if the controller ACCEPTs, scope is clean and
cost is inside the cap.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adf.cec.live import ClaudeCodeClient, LiveExecution, TaskSpec  # noqa: E402

REQUIRED = ("id", "title", "requirement", "allowed_paths", "acceptance")
HARNESS_PATHS = {"evidence/hook_denials.jsonl", "evidence/tool_events.jsonl"}


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:32]


def build_prompt(spec: dict) -> str:
    rules = "\n".join(f"- {rule}" for rule in spec.get("rules", []))
    acceptance = "\n".join(f"- {command}" for command in spec["acceptance"])
    allowed = "\n".join(f"- {path}" for path in spec["allowed_paths"])
    return f"""You are the ADF implementer subagent for task {spec["id"]}.

Requirement: {spec["requirement"]}
Title: {spec["title"]}

Context:
{spec.get("context", "").strip()}

Interface:
{spec.get("interface", "").strip()}

Allowed paths (only these may be created or modified):
{allowed}

Acceptance commands (ADF runs these itself; your claim is not the verdict):
{acceptance}

Rules:
{rules}
- Do not edit .claude, scripts, the plan manifest, evidence, CI, or any file
  outside the allowed paths.
- No network access, no package installs, no git commit/push/checkout.
- Write the test first, then implement, and run the acceptance commands.
- Stop when the commands pass. Report changed files and each command's exit
  code; do not invent results.
"""


def git(worktree: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=worktree, capture_output=True, text=True, check=False
    ).stdout


def changed_paths(worktree: Path) -> list[str]:
    lines = git(worktree, "status", "--porcelain", "--untracked-files=all").splitlines()
    paths = []
    for line in lines:
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        paths.append(path.strip('"'))
    return sorted(paths)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--spec", required=True)
    parser.add_argument("--worktree", required=True)
    parser.add_argument("--branch", default="")
    parser.add_argument("--evidence", required=True)
    parser.add_argument(
        "--reassess",
        action="store_true",
        help="recompute scope/cost verdict from an existing evidence record",
    )
    args = parser.parse_args()

    if args.reassess:
        path = Path(args.evidence)
        evidence = json.loads(path.read_text(encoding="utf-8"))
        allowed = {str(item) for item in evidence["spec"]["allowed_paths"]}
        original_changed = list(evidence["changed_paths"])
        harness_changed = [item for item in original_changed if item in HARNESS_PATHS]
        agent_changed = [item for item in original_changed if item not in HARNESS_PATHS]
        scope_ok = set(agent_changed).issubset(allowed)
        cost = evidence["result"]["session"].get("cost_usd") or 0.0
        cost_ok = cost <= float(evidence.get("cost_cap_usd", 1.0))
        evidence["changed_paths"] = agent_changed
        evidence["harness_changed"] = harness_changed
        evidence["scope_ok"] = scope_ok
        evidence["cost_ok"] = cost_ok
        evidence["pilot_passed"] = (
            evidence["result"]["decision"] == "ACCEPT" and scope_ok and cost_ok
        )
        path.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        print(
            json.dumps(
                {
                    "task": evidence["spec"]["id"],
                    "decision": evidence["result"]["decision"],
                    "scope_ok": scope_ok,
                    "cost_ok": cost_ok,
                    "pilot_passed": evidence["pilot_passed"],
                }
            )
        )
        return 0 if evidence["pilot_passed"] else 1

    spec_path = Path(args.spec)
    raw = spec_path.read_text(encoding="utf-8")
    spec = yaml.safe_load(raw)
    missing = [key for key in REQUIRED if key not in spec]
    if missing:
        raise SystemExit(f"spec is missing: {missing}")
    if not spec["acceptance"] or not all(
        str(command).startswith(("pytest ", "python -m pytest ", "ruff "))
        for command in spec["acceptance"]
    ):
        raise SystemExit("acceptance commands must be pytest or ruff")
    if not spec["allowed_paths"]:
        raise SystemExit("allowed_paths is empty")

    worktree = Path(args.worktree)
    if not worktree.exists():
        branch = args.branch or f"pilot/{spec['id']}"
        subprocess.run(
            ["git", "worktree", "add", "-b", branch, str(worktree), "HEAD"],
            cwd=ROOT,
            check=True,
        )

    prompt = build_prompt(spec)
    task = TaskSpec(
        task_id=str(spec["id"]),
        prompt=prompt,
        acceptance_commands=tuple(str(command) for command in spec["acceptance"]),
    )
    budget = spec.get("budget", {})
    client = ClaudeCodeClient(
        allowed_tools="Read,Write,Edit,Bash,Glob,Grep",
        permission_mode="acceptEdits",
        timeout=float(budget.get("timeout_s", 600)),
    )
    execution = LiveExecution(spec=task, cwd=worktree, client=client)
    started = time.monotonic()
    result = execution.run(max_turns=int(budget.get("max_turns", 30)))
    duration_s = round(time.monotonic() - started, 2)

    allowed = {str(path) for path in spec["allowed_paths"]}
    changed = changed_paths(worktree)
    agent_changed = [path for path in changed if path not in HARNESS_PATHS]
    harness_changed = [path for path in changed if path in HARNESS_PATHS]
    scope_ok = set(agent_changed).issubset(allowed)
    cost = result["session"].get("cost_usd") or 0.0
    cost_ok = cost <= float(budget.get("cost_cap_usd", 1.0))
    passed = result["decision"] == "ACCEPT" and scope_ok and cost_ok

    artifact_hashes = {
        path: hashlib.sha256((worktree / path).read_bytes()).hexdigest()
        for path in agent_changed
        if (worktree / path).is_file()
    }
    archive = Path(args.evidence).parent / f"{task.task_id}-worktree"
    archive.mkdir(parents=True, exist_ok=True)
    harness_archive: dict[str, str] = {}
    for name in ("hook_denials.jsonl", "tool_events.jsonl"):
        source = worktree / "evidence" / name
        if source.is_file():
            shutil.copy2(source, archive / name)
            harness_archive[name] = hashlib.sha256(source.read_bytes()).hexdigest()

    evidence = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "spec_path": str(spec_path),
        "spec": spec,
        "spec_digest": digest(raw),
        "prompt": prompt,
        "prompt_digest": digest(prompt),
        "worktree": str(worktree),
        "changed_paths": agent_changed,
        "artifact_hashes": artifact_hashes,
        "harness_changed": harness_changed,
        "harness_archive_sha256": harness_archive,
        "duration_s": duration_s,
        "scope_ok": scope_ok,
        "cost_cap_usd": budget.get("cost_cap_usd", 1.0),
        "cost_ok": cost_ok,
        "pilot_passed": passed,
        "result": result,
    }
    path = Path(args.evidence)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(evidence, indent=2), encoding="utf-8")

    print(
        json.dumps(
            {
                "task": task.task_id,
                "decision": result["decision"],
                "scope_ok": scope_ok,
                "cost_ok": cost_ok,
                "cost_usd": cost,
                "changed": agent_changed,
                "harness_changed": harness_changed,
            }
        )
    )
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
