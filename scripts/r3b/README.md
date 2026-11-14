# R3b offline fixture runner (v10)

Independent, reviewable artifacts for the R3b classifier functional matrix
C1–C19 (ADF-SEC-2026-0001). Referenced by `security-runbook-credential-rotation.md`
Step 3c v10 (F1–F5). These files are NOT run under the current authorization
boundary — functional matrix execution still needs a separate GO.

## Layout (all paths resolve relative to this directory — no /home/user/.hermes scratch deps)
- `r3b_fixture_runner.sh` — executable harness (mode 755). Invokes the committed
  classifier per case, captures stdout+stderr, asserts the expected exit code
  AND the recorded branch id, runs a canary-absence assertion for C14, invokes
  the REAL committed `r3b_test.sh` with local stubs for C19 (F1), and drives the
  schema-integrity branches by setting the classifier's actual consumed
  variables (R3B_SCHEMA / R3B_SCHEMA_SHA256 / PATH) for C15–C18 (F2).
- `fixtures/cN.json` (+ `cN.err`) — non-secret inputs in the REAL `bp` CLI
  shape (v11): success = stdout JSON (Result.Trn / Result.AccountId /
  ResponseMetadata.RequestId / Service=sts); failures = empty stdout, error text
  on stderr. c7 is intentionally malformed JSON, c11 DNS-error text, c12
  unattributable error text, per the v11 matrix.
- `fixtures/schema.json` — REAL schema pin (from the 2026-11-14 live capture).
  Its SHA-256 `c7f16d99555832a299668244f68aaa40a5ef64574900a55c82a39da83b5b9b05`
  is a constant in the runner so the classifier's fail-closed schema gate can be
  satisfied.
- `tools/r3b_test.sh`, `tools/r3b_classify.sh`, `tools/r3b_validate.py` —
  byte-exact copies of the runbook source (verified by SHA at commit time).
- `tools/bp_stub.sh` — harmless OFFLINE stand-in for the BytePlus CLI (C19 only);
  never contacts the network, reads no secrets, logs which BYTEPLUS_* vars it saw.
- `tools/jq_shim.py` — minimal jq-compatible dotted-path reader for environments
  without jq (mirrors the classifier's exact `jq -r '<path>' <file>` usage).
- `results/` — created at run time; git-ignored. One machine-readable JSON
  record per case (case, expected/actual exit, recorded branch id,
  canary_leaks, captured stdout+stderr).

## Invoke (mode 755 — direct execution, or explicitly via sh)
    sh scripts/r3b/r3b_fixture_runner.sh --all        # C1..C19
    sh scripts/r3b/r3b_fixture_runner.sh --case C14   # single case

Required env at run time (from the GO authorisation; the runner supplies
repository-local defaults so none are mandatory in the offline setting):
    PY=python3   JQ=<jq | tools/jq_shim.py>   R3B_AK_PRESENT  R3B_SK_PRESENT

## F1 — C19
C19 runs the REAL committed `tools/r3b_test.sh` (T2) with `R3B_BP=bp_stub.sh`
and `R3B_CLS=tools/r3b_classify.sh`. It asserts:
  C19a original-injection PRESENT  -> presence gate armed, T2 unset transform,
       BP stub invoked with empty AK/SK (fail-closed stubs -> 401 -> classifier
       PASS, exit 0);
  C19b original-injection ABSENT   -> gate NOT_TESTABLE (exit 3), stub NOT
       invoked.
The presence gate is NOT reimplemented in the runner; it runs only in
`r3b_test.sh` (the runner emulates BWS injection by exporting the two TF_VAR
vars in the child env, value-free).

## Scope
Offline synthetic fixtures only. Never calls BytePlus STS, never reads BWS
secrets, never executes the real `bp` binary, never touches Terraform/cloud.
Static syntax/lint checks (sh -n, py_compile, ruff) are the only checks run
under the current boundary; C1–C19 remain NOT executed until a separate GO.
