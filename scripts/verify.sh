#!/usr/bin/env bash
# ADF verification — exit codes are reported, never swallowed.
set -u

mkdir -p evidence

echo "=== ADF Verification ==="

python -m pytest -q
TEST_EXIT=$?

ruff check .
LINT_EXIT=$?

ruff format --check .
FORMAT_EXIT=$?

echo "=== Verification Summary ==="
echo "TEST_EXIT=$TEST_EXIT"
echo "LINT_EXIT=$LINT_EXIT"
echo "FORMAT_EXIT=$FORMAT_EXIT"

if [ "$TEST_EXIT" -ne 0 ] || [ "$LINT_EXIT" -ne 0 ] || [ "$FORMAT_EXIT" -ne 0 ]; then
    exit 1
fi

exit 0
