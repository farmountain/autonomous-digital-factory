#!/usr/bin/env python3
"""PreToolUse hook: constrained, default-deny command policy.

The command is parsed as a small command language, never matched as a string:
compound shell syntax is rejected outright, and every executable has its own
argument and path rules. Anything not explicitly approved is denied.

This is one layer, not a sandbox: container isolation, Claude Code permissions
and human approval still apply.
"""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import sys
from datetime import UTC, datetime
from pathlib import Path

POLICY_VERSION = "2.1.0"

SHELL_OPERATORS = ";&|<>()$`\\\n"
MAX_COMMAND_LENGTH = 4096

# Executables the harness may run, with the subcommands each one may use.
GIT_SUBCOMMANDS = frozenset({"status", "diff", "log", "show"})
RUFF_SUBCOMMANDS = frozenset({"check", "format"})
PYTHON_MODULES = frozenset({"pytest"})

# Flags that turn an allowed command into an arbitrary-code or arbitrary-write
# primitive even when the executable itself is approved.
DENIED_FLAGS = {
    "pytest": frozenset({"-p", "--pyargs", "--rootdir", "--basetemp", "--confcutdir"}),
    "ruff": frozenset({"--config"}),
    "git": frozenset({"-o", "--output", "--upload-pack", "--receive-pack"}),
    "python": frozenset(),
    "grep": frozenset(
        {
            "-f",
            "--file",
            "--exclude-from",
            "-r",
            "-R",
            "--recursive",
            "--include",
            "--exclude",
            "--exclude-dir",
        }
    ),
    "tail": frozenset({"-f", "--follow"}),
}

READ_ONLY = frozenset({"ls", "cat", "grep", "head", "tail", "wc"})
AUTH_COMMANDS = frozenset({"sudo", "ssh", "scp", "passwd", "login"})
WINDOWS_COMMANDS = frozenset(
    {
        "dir",
        "copy",
        "del",
        "move",
        "ren",
        "cls",
        "type",
        "where",
        "findstr",
        "powershell",
        "cmd",
        "ver",
    }
)
AUTH_KEYWORDS = ("login", "signin", "sign-in", "password", "passwd", "credential")

SECRET_PATH_PARTS = frozenset({".env", ".ssh", "secrets", "id_rsa", "id_ed25519"})


def policy_definition() -> dict:
    return {
        "version": POLICY_VERSION,
        "git": sorted(GIT_SUBCOMMANDS),
        "ruff": sorted(RUFF_SUBCOMMANDS),
        "python_modules": sorted(PYTHON_MODULES),
        "denied_flags": {key: sorted(value) for key, value in DENIED_FLAGS.items()},
        "path_scoped": sorted(READ_ONLY | {"pytest", "ruff"}),
        "secret_path_parts": sorted(SECRET_PATH_PARTS),
    }


def policy_digest() -> str:
    canonical = json.dumps(policy_definition(), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class Denial(Exception):
    """Raised with the operator-facing reason for a denial."""


def tokenize(command: str) -> list[str]:
    if not command.strip():
        raise Denial("Empty command.")
    if len(command) > MAX_COMMAND_LENGTH:
        raise Denial("Command is too long to evaluate.")
    if "\n" in command or "\r" in command:
        raise Denial("Multi-line commands are not approved.")

    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=SHELL_OPERATORS)
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError as error:
        raise Denial(f"Command cannot be parsed: {error}") from error

    if not tokens:
        raise Denial("Empty command.")

    for token in tokens:
        if any(character in token for character in ";&|<>()$`\\"):
            raise Denial("Compound or expanded shell syntax is not approved.")

    return tokens


def assert_path(token: str, root: Path) -> None:
    """Deny paths that escape the repository or touch secret material."""
    if token.startswith("-") or token in {"."}:
        if token == ".":
            return
        return

    candidate = Path(token)

    if candidate.is_absolute():
        raise Denial(f"Absolute paths are not approved: {token}")

    resolved = (root / candidate).resolve()

    if resolved != root and root not in resolved.parents:
        raise Denial(f"Path escapes the repository: {token}")

    if any(part in SECRET_PATH_PARTS for part in candidate.parts):
        raise Denial(f"Secret path is not readable: {token}")


def check_arguments(family: str, arguments: list[str], root: Path) -> None:
    for argument in arguments:
        if argument in DENIED_FLAGS.get(family, frozenset()):
            raise Denial(f"Flag {argument} is not approved for {family}.")
        assert_path(argument, root)


def check_executable(tokens: list[str], root: Path) -> None:
    executable = tokens[0]

    if "/" in executable or executable.startswith("."):
        raise Denial("Executable must be a bare command name.")

    arguments = tokens[1:]

    if executable == "pytest":
        check_arguments("pytest", arguments, root)
        return

    if executable == "ruff":
        if not arguments or arguments[0] not in RUFF_SUBCOMMANDS:
            raise Denial("ruff requires the check or format subcommand.")
        check_arguments("ruff", arguments[1:], root)
        return

    if executable in READ_ONLY:
        check_arguments(executable, arguments, root)
        return

    if executable == "git":
        if not arguments:
            raise Denial("git requires an approved subcommand.")
        if arguments[0] not in GIT_SUBCOMMANDS:
            raise Denial(f"git subcommand {arguments[0]!r} is not approved.")
        for argument in arguments[1:]:
            if argument in DENIED_FLAGS["git"] or argument.startswith("--output"):
                raise Denial(f"Flag {argument} is not approved for git.")
        return

    if executable in {"python", "python3"}:
        if len(arguments) < 2 or arguments[0] != "-m":
            raise Denial("python is approved only as: python -m <approved module>.")
        if arguments[1] not in PYTHON_MODULES:
            raise Denial(f"Module {arguments[1]!r} is not approved.")
        # Validate the module's own arguments under that module's rules,
        # so `python -m pytest -p plugin` inherits pytest's denied flags.
        check_arguments(arguments[1], arguments[2:], root)
        return

    raise Denial(f"Executable {executable!r} is not approved.")


def check_policy(command: str, root: Path) -> None:
    tokens = tokenize(command)
    check_executable(tokens, root)


def classify(command: str) -> str:
    lowered = command.lower()
    first = lowered.split()[0] if lowered.split() else ""
    if first in WINDOWS_COMMANDS:
        return "WRONG_PLATFORM"
    if first in {"gh", "docker"} and any(word in lowered for word in AUTH_KEYWORDS):
        return "USER_ACTION_REQUIRED"
    if first in AUTH_COMMANDS:
        return "USER_ACTION_REQUIRED"
    if any(character in command for character in ";|&<>`$\n"):
        return "SHELL_SYNTAX"
    return "POLICY"


def advice(code: str) -> str:
    if code == "USER_ACTION_REQUIRED":
        return (
            "Do not retry automatically. Ask the human to complete "
            "authentication, then rerun only after they confirm."
        )
    if code == "WRONG_PLATFORM":
        return "Do not retry. This is not a POSIX command; use the Linux equivalent."
    if code == "SHELL_SYNTAX":
        return (
            "Use one command per call with no pipes, operators or substitution; "
            "retry as separate calls."
        )
    return "Do not retry the same command; use an approved read/search tool."


def decide(command: str, root: Path) -> tuple[bool, str]:
    try:
        check_policy(command, root)
    except Denial as denial:
        return False, str(denial)
    return True, "approved"


def record_denial(
    payload: dict, command: str, reason: str, code: str = "POLICY"
) -> None:
    """Append a denial record so a real session's blocked attempt is auditable.

    Only real Claude Code sessions (UUID session ids) are recorded: tests and
    manual probes must not mutate the repository evidence store.
    """
    session_id = str(payload.get("session_id") or "")
    if not re.fullmatch(
        r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", session_id
    ):
        return
    try:
        record = {
            "timestamp": datetime.now(UTC).isoformat(),
            "session": payload.get("session_id"),
            "tool": payload.get("tool_name"),
            "command": command[:300],
            "reason": reason,
            "code": code,
            "cwd": str(Path.cwd()),
        }
        path = Path("evidence/hook_denials.jsonl")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record) + "\n")
    except OSError:
        pass


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    if "--policy-digest" in argv:
        print(json.dumps({"version": POLICY_VERSION, "digest": policy_digest()}))
        return 0

    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        print("ADF POLICY DENIED: Invalid hook input.", file=sys.stderr)
        return 2

    if payload.get("tool_name") != "Bash":
        return 0

    command = (payload.get("tool_input") or {}).get("command", "")

    if not isinstance(command, str):
        print("ADF POLICY DENIED: Command must be a string.", file=sys.stderr)
        return 2

    allowed, reason = decide(command, Path.cwd())

    if allowed:
        return 0

    code = classify(command)
    record_denial(payload, command, reason, code)
    if code == "USER_ACTION_REQUIRED":
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "ask",
                        "permissionDecisionReason": f"{reason}. {advice(code)}",
                    }
                }
            )
        )
        return 0
    print(f"ADF POLICY DENIED [{code}]: {reason}", file=sys.stderr)
    print(f"ADF GUARD: {advice(code)}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
