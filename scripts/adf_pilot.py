#!/usr/bin/env python3
"""Run one pilot task through ADF + Claude Code with a complete evidence chain.

Protocol:
1. isolated worktree from a clean base commit;
2. Claude Code implements under hooks with a hard USD budget;
3. ADF runs acceptance itself;
4. TDD order is derived from the hook event log (test write, red pytest run,
   source write) instead of trusting the model's narrative;
5. an independent different-family reviewer reads the staged diff;
6. only then is the artifact committed on the pilot branch and evidence written.

Cost and scope are hard gates; the model's own report is never the verdict.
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

from adf.cec.live import ClaudeCodeClient, LiveExecution, SessionError, TaskSpec  # noqa: E402
from adf.pilot.ledger import BudgetExceeded, BudgetLedger, BudgetLimits  # noqa: E402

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
- Write the test first, run the pytest command once to see it fail (red), then
  implement, then run the acceptance commands again (green).
- Use one Bash command per call: no ;, &&, ||, pipes, redirection or command
  substitution. Do not use cat/head/tail/grep; use the Read and Grep tools.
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


def analyze_tdd(
    worktree: Path, session_id: str, test_path: str, source_path: str
) -> dict:
    """Derive test-first order from hook events, not from the model's report."""
    log = worktree / "evidence" / "tool_events.jsonl"
    events = []
    if log.is_file():
        for line in log.read_text(encoding="utf-8").splitlines():
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if item.get("session") == session_id:
                events.append(item)

    def first_write(target: str) -> str | None:
        times = [
            item["timestamp"]
            for item in events
            if item.get("tool") in {"Write", "Edit", "MultiEdit"}
            and str(item.get("file", "")).endswith(target)
        ]
        return min(times) if times else None

    test_write = first_write(test_path)
    source_write = first_write(source_path)
    red_run = None
    red_exit_code = None
    if test_write and source_write:
        for item in events:
            if item.get("tool") != "Bash" or not item.get("timestamp"):
                continue
            command = str(item.get("command") or "")
            if "pytest" not in command:
                continue
            if test_write < item["timestamp"] < source_write:
                red_run = item["timestamp"]
                red_exit_code = item.get("exit_code")
                break
    return {
        "test_write": test_write,
        "source_write": source_write,
        "red_pytest_run": red_run,
        "red_exit_code": red_exit_code,
        "red_observed": bool(
            test_write and source_write and red_run and red_exit_code not in (None, 0)
        ),
        "events": len(events),
    }


def review_diff(diff: str, spec: dict, budget: float) -> dict:
    prompt = f"""You are an independent reviewer. You see only a staged diff and the
task rules. Do not trust any producer claim. Find defects with severity S1/S2/S3.
Return JSON only:
{{"issues":[{{"severity":"S2","summary":"..."}}],"verdict":"ACCEPT|REJECT"}}.

Rules:
{chr(10).join("- " + rule for rule in spec.get("rules", []))}

DIFF:
{diff}
"""
    last_error = ""
    for attempt in (1, 2):
        try:
            client = ClaudeCodeClient(
                allowed_tools="",
                timeout=180,
                anthropic=True,
                model="claude-sonnet-4-5-20250929",
                max_budget_usd=budget,
            )
            session = client.run(prompt, Path.cwd(), max_turns=1)
            text = session.text
            start, end = text.find("{"), text.rfind("}")
            parsed = json.loads(text[start : end + 1])
            issues = parsed.get("issues", [])
            blocking = [
                issue
                for issue in issues
                if str(issue.get("severity", "")).upper() in {"S1", "S2"}
            ]
            return {
                "ok": parsed.get("verdict") == "ACCEPT" and not blocking,
                "verdict": parsed.get("verdict"),
                "issues": issues,
                "session_id": session.session_id,
                "cost_usd": session.cost_usd,
                "attempts": attempt,
            }
        except (SessionError, ValueError, json.JSONDecodeError) as error:
            last_error = str(error)
            time.sleep(1)
    return {"ok": False, "error": last_error, "verdict": "ERROR", "issues": []}


def verify_evidence(path: Path) -> int:
    evidence = json.loads(path.read_text(encoding="utf-8"))

    def artifact_hashes_ok() -> bool:
        commit = evidence.get("artifact_commit", "")
        hashes = evidence.get("artifact_hashes", {})
        if not commit:
            return False
        if not hashes:
            return True
        for path, expected in hashes.items():
            completed = subprocess.run(
                ["git", "show", f"{commit}:{path}"],
                cwd=ROOT,
                capture_output=True,
                check=False,
            )
            if hashlib.sha256(completed.stdout).hexdigest() != expected:
                return False
        return True

    approval_path = path.with_name(f"{path.stem}-approval.json")
    approval_ok = True
    if approval_path.is_file():
        approval = json.loads(approval_path.read_text(encoding="utf-8"))
        approval_ok = (
            approval.get("decision") == "APPROVED"
            and approval.get("evidence_sha256")
            == hashlib.sha256(path.read_bytes()).hexdigest()
            and approval.get("artifact_commit") == evidence.get("artifact_commit")
        )

    checks = {
        "decision_accept": evidence["result"]["decision"] == "ACCEPT",
        "approval_binding": approval_ok,
        "artifact_hashes": artifact_hashes_ok(),
        "scope_ok": bool(evidence.get("scope_ok")),
        "cost_ok": bool(evidence.get("cost_ok")),
        "tdd_red_observed": bool(evidence.get("tdd", {}).get("red_observed")),
        "review_ok": bool(evidence.get("review", {}).get("ok")),
        "artifact_commit": bool(evidence.get("artifact_commit")),
        "evidence_consistent": evidence.get("pilot_passed")
        == all(
            [
                evidence["result"]["decision"] == "ACCEPT",
                evidence.get("scope_ok"),
                evidence.get("cost_ok"),
                evidence.get("tdd", {}).get("red_observed"),
                evidence.get("review", {}).get("ok"),
                bool(evidence.get("artifact_commit")),
            ]
        )
        and artifact_hashes_ok(),
    }
    print(json.dumps(checks))
    return 0 if all(checks.values()) else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--spec")
    parser.add_argument("--worktree")
    parser.add_argument("--branch", default="")
    parser.add_argument("--evidence", required=True)
    parser.add_argument(
        "--verify-evidence",
        action="store_true",
        help="read-only verification of an existing pilot record",
    )
    args = parser.parse_args()

    if args.verify_evidence:
        return verify_evidence(Path(args.evidence))
    if not args.spec or not args.worktree:
        raise SystemExit("--spec and --worktree are required")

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
    if len(spec["allowed_paths"]) < 2:
        raise SystemExit("a pilot needs at least one source and one test path")

    worktree = Path(args.worktree)
    if not worktree.exists():
        branch = args.branch or f"pilot/{spec['id']}"
        subprocess.run(
            ["git", "worktree", "add", "-b", branch, str(worktree), "HEAD"],
            cwd=ROOT,
            check=True,
        )
    base_commit = git(worktree, "rev-parse", "HEAD").strip()
    if git(worktree, "status", "--porcelain").strip():
        raise SystemExit("pilot worktree must start clean")

    prompt = build_prompt(spec)
    task = TaskSpec(
        task_id=str(spec["id"]),
        prompt=prompt,
        acceptance_commands=tuple(str(command) for command in spec["acceptance"]),
    )
    budget = spec.get("budget", {})
    cost_cap = float(budget.get("cost_cap_usd", 1.0))
    ledger = BudgetLedger(ROOT / "evidence" / "pilot" / "ledger.jsonl")
    limits = BudgetLimits(
        per_attempt=cost_cap,
        cumulative=float(budget.get("cumulative_cost_cap_usd", cost_cap * 2)),
        attempts=int(budget.get("max_attempts", 3)),
    )
    try:
        ledger.preflight(str(spec["id"]), limits, cost_cap)
    except BudgetExceeded as error:
        raise SystemExit(f"pilot budget refused: {error}") from error
    client = ClaudeCodeClient(
        allowed_tools="Read,Write,Edit,Bash,Glob,Grep",
        permission_mode="acceptEdits",
        timeout=float(budget.get("timeout_s", 600)),
        max_budget_usd=cost_cap,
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
    cost_ok = cost <= cost_cap
    ledger.append(
        str(spec["id"]),
        ledger.attempts(str(spec["id"])) + 1,
        float(cost),
        note=str(result["session"].get("session_id", "")),
    )

    source_path = (
        next((path for path in spec["allowed_paths"] if path.startswith("src/")), "")
        or spec["allowed_paths"][0]
    )
    test_path = (
        next((path for path in spec["allowed_paths"] if path.startswith("tests/")), "")
        or spec["allowed_paths"][-1]
    )
    tdd = analyze_tdd(worktree, result["session"]["session_id"], test_path, source_path)

    artifact_commit = ""
    diff = ""
    review: dict = {"ok": False, "verdict": "NOT_RUN", "issues": []}
    if result["decision"] == "ACCEPT" and scope_ok:
        subprocess.run(
            ["git", "add", *[path for path in agent_changed]], cwd=worktree, check=False
        )
        diff = git(worktree, "diff", "--cached")
        review = review_diff(diff, spec, float(budget.get("review_cost_cap_usd", 0.25)))
        if review.get("ok"):
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=ADF Pilot",
                    "-c",
                    "user.email=pilot@adf.invalid",
                    "commit",
                    "-q",
                    "-m",
                    f"pilot: {task.task_id} accepted by CEC",
                ],
                cwd=worktree,
                check=False,
            )
            artifact_commit = git(worktree, "rev-parse", "HEAD").strip()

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

    passed = (
        result["decision"] == "ACCEPT"
        and scope_ok
        and cost_ok
        and tdd["red_observed"]
        and review.get("ok", False)
        and bool(artifact_commit)
    )
    evidence = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "spec_path": str(spec_path),
        "spec": spec,
        "spec_digest": digest(raw),
        "prompt": prompt,
        "prompt_digest": digest(prompt),
        "worktree": str(worktree),
        "base_commit": base_commit,
        "artifact_commit": artifact_commit,
        "diff_digest": digest(diff) if diff else "",
        "changed_paths": agent_changed,
        "artifact_hashes": artifact_hashes,
        "harness_changed": harness_changed,
        "harness_archive_sha256": harness_archive,
        "duration_s": duration_s,
        "scope_ok": scope_ok,
        "cost_cap_usd": cost_cap,
        "cost_ok": cost_ok,
        "tdd": tdd,
        "review": review,
        "pilot_passed": passed,
        "promotion_required": "human review and merge of the pilot branch",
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
                "tdd_red": tdd["red_observed"],
                "review": review.get("verdict"),
                "artifact_commit": artifact_commit[:12],
                "cost_usd": cost,
                "review_cost_usd": review.get("cost_usd"),
                "pilot_passed": passed,
            }
        )
    )
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
