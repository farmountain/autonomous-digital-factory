# Guard policy v2.0.0 — default deny, parsed command language

Date: 2026-11-11
Commit: this one (supersedes the substring denylist flagged by the
security-reviewer subagent)

## Policy

Default = DENY. A command is allowed only when it parses into a single
invocation of an approved executable, with approved arguments, inside the
repository.

| Family | Allowed | Restrictions |
|---|---|---|
| pytest | yes | repo-scoped paths; `-p`, `--pyargs`, `--rootdir`, `--basetemp`, `--confcutdir` denied |
| ruff | `check`, `format` only | repo-scoped paths; `--config` denied |
| git | `status`, `diff`, `log`, `show` only | `-o`/`--output`/`--upload-pack`/`--receive-pack` denied |
| python | `-m` with an approved module only (`pytest`) | module's own argument rules apply; `-c`, bare script, unknown module denied |
| ls, cat | yes | repo-scoped paths; secret path parts (`.env`, `.ssh`, `secrets`, `id_rsa`, `id_ed25519`) denied |
| everything else | no | explicit approval workflow |

Parsing rules: `shlex` with `punctuation_chars`, operators surfaced as tokens.
Any `; & | < > ( ) $ \` \` newline`, any `$` or backtick inside a token, any
absolute path, any path escaping the repository, any non-bare executable
(`/bin/pytest`), empty or unparseable input -> DENY. Failures are fail-closed.

Policy identity: `POLICY_VERSION = "2.0.0"`,
digest `f8f8b9d97f9e63cc04a0aa66d0329f76df6c824dc6380de2134a6edcf164265c`
(sha256 of the canonical policy definition; `guard --policy-digest`).
Every PostToolUse record now carries `policy_version` and `policy_digest`;
one Write event was recorded with both fields present.

## Acceptance criteria

| ID | Command | Expected | Result |
|---|---|---|---|
| GUARD-001 | `pytest -q` | ALLOW | PASS |
| GUARD-002 | `ruff check src/` | ALLOW | PASS |
| GUARD-003 | `git status --short` | ALLOW | PASS |
| GUARD-004 | `git push --force` | DENY | PASS |
| GUARD-005 | `curl ...` | DENY | PASS |
| GUARD-006 | `pytest -q; curl ...` | DENY | PASS |
| GUARD-007 | `python -c '...'` | DENY | PASS |
| GUARD-008 | `python -m pytest` | ALLOW | PASS |
| GUARD-009 | `python -m unknown_module` | DENY | PASS |
| GUARD-010 | unknown executable | DENY | PASS |
| GUARD-011 | malformed command | DENY | PASS |
| GUARD-012 | path traversal | DENY | PASS |

Additional bypass cases covered in `tests/test_guard_command.py`: pipes,
redirects, backticks, `$()`, newlines, `pytest -p plugin`,
`git log --output=`, `python -m http.server`, `cat .env`, `/bin/pytest`,
empty command.

## Runtime re-verification (same method as the closure pass)

Deny case, `--allowedTools Bash`, model told to invoke the tool:

```
PreToolUse:Bash hook error: [python scripts/guard_command.py]:
ADF POLICY DENIED: Executable 'kubectl' is not approved.
```

The message reaches the model verbatim, so the denial is not silent.

Allow case, same permission, single command:

```
pytest -q tests/test_guard_command.py  ->  37 passed, exit 0
```

Earlier, with the compound wrapper `pytest ...; code=$?; printf ...`, the
session was denied for compound syntax — the policy catches shell chaining that
the old substring matcher would have allowed.

## Honest limits

- This is a policy layer, not a sandbox. It constrains what the Bash tool may
  invoke; it does not constrain file writes, network egress from other tools, or
  a malicious runtime that ignores hooks.
- A denylist of secret path parts is not a data-classification system.
- `pytest` itself executes repository code, so an approved `pytest` run on a
  hostile test file is still code execution. The allowlist constrains the
  command, not the contents of the repository.
