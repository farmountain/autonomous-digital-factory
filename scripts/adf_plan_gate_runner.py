"""ADF 12-week plan gate runner.

Reads docs/planning/adf-12-week-plan.yaml and executes each session's
acceptance commands. Writes one evidence record per session, an aggregate
status file, and a standing reminder list for every gate that is not PASS.

A session is PASS only when every acceptance command exits 0 and the evidence
record was written by this runner. Missing session test files are
NOT_IMPLEMENTED (an open gate), not a failure. A command that runs and exits
non-zero is FAIL.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

RUNNER_VERSION = "2.0.0"

REPO = Path(__file__).resolve().parents[1]
MANIFEST = REPO / "docs" / "planning" / "adf-12-week-plan.yaml"
EVIDENCE_DIR = REPO / "evidence" / "plan" / "sessions"
STATUS_FILE = REPO / "evidence" / "plan" / "status.json"
REMINDERS = REPO / "docs" / "planning" / "OPEN-GATE-REMINDERS.md"

STATUSES = {"PASS", "FAIL", "NOT_IMPLEMENTED"}


def load_manifest(path: Path = MANIFEST) -> dict:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]


def git_state(cwd: Path = REPO) -> dict[str, Any]:
    try:
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=cwd, capture_output=True, text=True
        ).stdout.strip()
        dirty = bool(
            subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=cwd,
                capture_output=True,
                text=True,
            ).stdout.strip()
        )
        return {"commit": head, "dirty": dirty}
    except OSError:
        return {"commit": "", "dirty": True}


def run_command(
    command: str, *, cwd: Path = REPO, timeout: int = 600
) -> tuple[int, str]:
    try:
        completed = subprocess.run(
            command,
            shell=True,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as error:
        partial = (
            (error.stdout or b"")
            if isinstance(error.stdout, bytes)
            else (error.stdout or "")
        )
        text = (
            partial.decode("utf-8", "replace")
            if isinstance(partial, bytes)
            else partial
        )
        return 124, f"TIMEOUT after {timeout}s\n{text}"
    output = (completed.stdout or "") + (completed.stderr or "")
    return completed.returncode, output


def resolve_command(command: str) -> str:
    """Run tools with the same interpreter as this runner (project venv)."""
    if command.startswith("pytest "):
        return f'"{sys.executable}" -m pytest ' + command[len("pytest ") :]
    if command.startswith("ruff "):
        return f'"{sys.executable}" -m ruff ' + command[len("ruff ") :]
    return command


def run_session(session: dict, *, cwd: Path = REPO) -> dict:
    test_file = cwd / session["test_file"]
    started = datetime.now(UTC).isoformat()
    state = git_state(cwd)
    base = {
        "session_id": session["id"],
        "runner_version": RUNNER_VERSION,
        "python": sys.version.split()[0],
        "commit": state["commit"],
        "dirty": state["dirty"],
        "started_at": started,
    }
    if not test_file.is_file():
        return {
            **base,
            "status": "NOT_IMPLEMENTED",
            "reason": f"session test file missing: {session['test_file']}",
            "acceptance": [],
        }

    results = []
    for ac in session["acceptance"]:
        verify = str(ac["verify"])
        if not verify.startswith(("pytest ", "ruff ")):
            message = "rejected: acceptance command is not an approved executable"
            results.append(
                {
                    "id": ac["id"],
                    "statement": ac["statement"],
                    "command": verify,
                    "executed": "",
                    "exit_code": None,
                    "skipped": 0,
                    "output": message,
                    "output_digest": _digest(message),
                    "output_tail": message,
                    "passed": False,
                    "rejected": True,
                }
            )
            continue
        executed = resolve_command(verify)
        rc, output = run_command(executed, cwd=cwd)
        match = re.search(r"(\d+) skipped", output)
        skipped = int(match.group(1)) if match else 0
        results.append(
            {
                "id": ac["id"],
                "statement": ac["statement"],
                "command": ac["verify"],
                "executed": executed,
                "exit_code": rc,
                "skipped": skipped,
                "output": output,
                "output_digest": _digest(output),
                "output_tail": output[-2000:],
                "passed": rc == 0 and skipped == 0,
            }
        )

    failed = [r for r in results if not r["passed"]]
    return {
        **base,
        "status": "FAIL" if failed else "PASS",
        "reason": (
            "; ".join(
                f"{r['id']} exit={r['exit_code']} skipped={r['skipped']}"
                for r in failed
            )
            if failed
            else ""
        ),
        "completed_at": datetime.now(UTC).isoformat(),
        "acceptance": results,
    }


def write_evidence(record: dict, *, evidence_dir: Path = EVIDENCE_DIR) -> Path:
    evidence_dir.mkdir(parents=True, exist_ok=True)
    path = evidence_dir / f"{record['session_id']}.json"
    path.write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return path


def summarise(
    manifest: dict,
    records: list[dict],
    *,
    status_file: Path = STATUS_FILE,
    reminders: Path = REMINDERS,
) -> dict:
    by_id = {r["session_id"]: r for r in records}
    previous: dict[str, dict] = {}
    if status_file.is_file():
        try:
            previous = {
                row["id"]: row
                for row in json.loads(status_file.read_text(encoding="utf-8")).get(
                    "sessions", []
                )
            }
        except (json.JSONDecodeError, KeyError):
            previous = {}

    rows = []
    for session in manifest["sessions"]:
        record = by_id.get(session["id"])
        prior = previous.get(session["id"])
        if record:
            status_value = record["status"]
            reason = record.get("reason", "")
        elif prior and prior.get("status") != "NOT_RUN":
            status_value = prior["status"]
            reason = prior.get("reason", "")
        else:
            status_value = "NOT_RUN"
            reason = ""
        rows.append(
            {
                "id": session["id"],
                "week": session["week"],
                "title": session["title"],
                "gates": session["gates"],
                "status": status_value,
                "reason": reason,
            }
        )

    counts = {status: 0 for status in ("PASS", "FAIL", "NOT_IMPLEMENTED", "NOT_RUN")}
    for row in rows:
        counts[row["status"]] += 1

    status = {
        "generated_at": datetime.now(UTC).isoformat(),
        "runner_version": RUNNER_VERSION,
        "commit": git_state().get("commit", ""),
        "counts": counts,
        "sessions": rows,
    }
    status_file.parent.mkdir(parents=True, exist_ok=True)
    status_file.write_text(
        json.dumps(status, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    open_rows = [row for row in rows if row["status"] != "PASS"]
    lines = [
        "# ADF 12-week plan — open gate reminders",
        "",
        f"Generated: {status['generated_at']}",
        (
            f"PASS {counts['PASS']} / FAIL {counts['FAIL']} / "
            f"NOT_IMPLEMENTED {counts['NOT_IMPLEMENTED']} / NOT_RUN {counts['NOT_RUN']}"
        ),
        "",
        "A session is PASS only when every acceptance command exits 0. These gates",
        "stay open until then; they do not stop later sessions from running.",
        "",
    ]
    for row in open_rows:
        lines.append(f"- [ ] {row['id']} — {row['title']} — {row['status']}")
        if row["reason"]:
            lines.append(f"      reason: {row['reason']}")
        lines.append(f"      gates: {', '.join(row['gates'])}")
    if not open_rows:
        lines.append("- none: all sessions PASS")
    lines.append("")
    reminders.write_text("\n".join(lines), encoding="utf-8")
    return status


def check_evidence(
    session_id: str,
    *,
    evidence_dir: Path = EVIDENCE_DIR,
    allow_stale_commit: bool = False,
    current_commit: str | None = None,
    strict_commit: bool = False,
) -> int:
    path = evidence_dir / f"{session_id}.json"
    if not path.is_file():
        print(f"MISSING {path}")
        return 1
    record = json.loads(path.read_text(encoding="utf-8"))
    if record.get("status") != "PASS":
        print(f"NOT PASS {session_id}: {record.get('status')}")
        return 1
    if not record.get("acceptance"):
        print(f"NO ACCEPTANCE RECORD {session_id}")
        return 1
    for ac in record["acceptance"]:
        if not ac.get("passed"):
            print(f"ACCEPTANCE NOT GREEN {session_id}: {ac.get('id')}")
            return 1
        if ac.get("skipped", 0) != 0:
            print(f"SKIPPED TESTS {session_id}: {ac.get('id')}")
            return 1
        stored = ac.get("output")
        if stored is not None and _digest(stored) != ac.get("output_digest"):
            print(f"DIGEST MISMATCH {session_id}: {ac.get('id')}")
            return 1
    head = (
        current_commit if current_commit is not None else git_state().get("commit", "")
    )
    if (
        head
        and record.get("commit")
        and record["commit"] != head
        and not allow_stale_commit
    ):
        print(f"STALE COMMIT {session_id}: {record['commit'][:12]} != {head[:12]}")
        return 1 if strict_commit else 0
    print(f"OK {session_id} commit={(record.get('commit') or 'unknown')[:12]}")
    return 0


def verify_all(
    *,
    evidence_dir: Path = EVIDENCE_DIR,
    allow_stale_commit: bool = False,
    strict_commit: bool = False,
) -> int:
    head = git_state().get("commit", "")
    failures = 0
    paths = sorted(evidence_dir.glob("*.json"))
    if not paths:
        print(f"NO EVIDENCE in {evidence_dir}")
        return 1
    for path in paths:
        if check_evidence(
            path.stem,
            evidence_dir=evidence_dir,
            allow_stale_commit=allow_stale_commit,
            current_commit=head,
            strict_commit=strict_commit,
        ):
            failures += 1
    print(f"VERIFIED {len(paths) - failures}/{len(paths)}")
    return 0 if failures == 0 else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--session", help="run one session id, e.g. W6-D1")
    target.add_argument("--all", action="store_true", help="run every session")
    target.add_argument("--check-evidence", metavar="ID", help="verify a record")
    target.add_argument(
        "--verify-all", action="store_true", help="verify every evidence record"
    )
    parser.add_argument(
        "--fail-on-fail",
        action="store_true",
        help="exit non-zero when a session FAILs (default: report only)",
    )
    parser.add_argument(
        "--allow-stale-commit",
        action="store_true",
        help="accept evidence recorded at an older commit without flagging",
    )
    parser.add_argument(
        "--strict-commit",
        action="store_true",
        help="treat evidence recorded at another commit as a failure",
    )
    args = parser.parse_args(argv)

    if args.check_evidence:
        return check_evidence(
            args.check_evidence,
            allow_stale_commit=args.allow_stale_commit,
            strict_commit=args.strict_commit,
        )
    if args.verify_all:
        return verify_all(
            allow_stale_commit=args.allow_stale_commit,
            strict_commit=args.strict_commit,
        )

    manifest = load_manifest()
    by_id = {session["id"]: session for session in manifest["sessions"]}
    if args.session:
        if args.session not in by_id:
            print(f"unknown session {args.session}", file=sys.stderr)
            return 2
        selected = [by_id[args.session]]
    else:
        selected = manifest["sessions"]

    records = []
    for session in selected:
        record = run_session(session)
        write_evidence(record)
        records.append(record)
        line = f"{session['id']}: {record['status']} {record.get('reason', '')}"
        print(line.rstrip())

    status = summarise(manifest, records)
    print(json.dumps(status["counts"], sort_keys=True))
    if args.fail_on_fail and status["counts"]["FAIL"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
