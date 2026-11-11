# Audit and evidence integrity

Append-only hash chain (index, prev hash, payload hash) over JSONL, resuming from
disk after restart — a tabletop run exposed a forked-chain defect that is now
regression-tested. Verification detects modified payloads, deletions and
reordering.

Hashing is not proof of truth: a forged, internally consistent chain verifies
clean, and a test keeps that limitation visible. Independent signing keys,
retention locks and external notarisation are NOT IMPLEMENTED.

Evidence: src/adf/audit/, tests/test_audit_chain.py,
evidence/week5/incidents/*.audit.jsonl.
