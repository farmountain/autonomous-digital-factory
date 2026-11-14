# R3b offline fixture runner (v9)

Independent, reviewable artifacts for the R3b classifier functional matrix
C1–C19 (ADF-SEC-2026-0001). These files are the REAL implementation, referenced
by `security-runbook-credential-rotation.md` Step 3c v9 (R2). They are NOT run
under the current authorization boundary — execution of the matrix still needs
a separate GO.

Layout
- `r3b_fixture_runner.sh` — executable harness. Invokes the classifier per case,
  captures stdout+stderr, asserts expected exit codes, asserts canary-absence
  for C14, exercises the r3b_test.sh presence-gate path (C19) and the
  schema-integrity branches C15–C18 under controlled PATH/file/digest, and
  writes a machine-readable JSON result record per case into `results/`.
- `fixtures/cN.json` (+ `cN.err`) — synthetic non-secret inputs. c7 is
  intentionally malformed JSON, c11 DNS-error text, c12 unattributable-error
  text (deliberately non-JSON, per the matrix).
- `tools/` — copies of `r3b_test.sh`, `r3b_classify.sh`, `r3b_validate.py`
  (same source as the runbook; kept here so the runner is self-contained).
- `results/` — created at run time; git-ignored output records.

Run (only after a separate GO)
    scripts/r3b/r3b_fixture_runner.sh --all        # C1..C19
    scripts/r3b/r3b_fixture_runner.sh --case C14   # single case

Required env at run time (from the GO authorisation):
    R3B_SCHEMA=<approved schema pin>  R3B_SCHEMA_SHA256=<approved 64-hex>
    JQ=<jq>  PY=python3  R3B_VALIDATOR=<path>

Scope: offline synthetic fixtures only. Never calls BytePlus STS, never reads
BWS secrets, never executes the `bp` binary.
