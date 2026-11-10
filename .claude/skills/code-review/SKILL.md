---
name: code-review
description: Review a change for correctness, security and regression risk. Use before merging or accepting any task.
---

# Code Review

## Review dimensions

- Correctness against the stated acceptance criteria.
- Security: trust boundaries, input validation, secret handling.
- Regressions: behaviour that existing tests do not cover.
- Complexity: does the change add necessary structure only?
- Test quality: would the tests fail if the behaviour regressed?
- Evidence: are the claimed results backed by executed commands?

## Adversarial review

Ask how the change could be wrong rather than why it looks right:

- What input breaks it?
- What happens on the error path?
- Which invariant is only asserted, not enforced?
- Which test would still pass if the feature were deleted?

## Findings

Classify each finding as BLOCKING, MAJOR, MINOR or NIT, with file:line and a
concrete reproduction. Do not report style preferences as blocking.

## Output

Verdict (APPROVE / REQUEST CHANGES), findings by severity, and the evidence
reviewed. A review without a verdict is not a review.
