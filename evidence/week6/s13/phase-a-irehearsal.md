# Phase A — I3 external-infrastructure rehearsal (local, self-hosted record)

Commit target: test_phase_a_irehearsal.py (5 tests, green). Synthetic requests only;
zero planner calls. No candidate adoption, no baseline replacement.

## What was exercised against REAL local infrastructure

1. Protected Git server: a real bare repo with `receive.denyNonFastForwards=true` and a
   pre-receive hook enforcing two DISTINCT signing keys (presented server-side via
   GIT_REQ_KEYS).
   - Single key  -> push REJECTED ("trust-root change requires two DISTINCT keys").
   - Two keys    -> push ACCEPTED.
   - Force push  -> REJECTED by denyNonFastForwards ("non-fast-forward").
2. Witness shortfall detection: a trust-root-declared schedule of 5 rows vs only 2
   witnessed publications -> shortfall detected (INVALID trigger path).
3. Clean-clone independent verification: the trust root is cloned to a clean checkout
   and the independent verifier reproduces identical digests for a synthetic bundle.
4. Content-addressed read-only image: a pinned module loads; a tampered module is
   refused at load (hash-or-exec closure).

## What remains outstanding (honest boundary)

The exercised server is LOCAL and the signing "keys" are local fingerprints, not the
user's real third-party host/keys. Live-cloud rehearsal — a third-party hosted witness
in a separate trust domain, a protected branch holding real two-person credentials,
provider-supported signing, and a deployment-grade content-addressed runtime image —
is NOT performed because no external infrastructure or real provider keys were
provided in this environment. The controls' enforcement logic is the same; their
deployment-grade authenticity still requires the real environment.

## Status

I3 local rehearsal: PASS (5/5 tests, host + container suite green, Ruff clean).
I3 cloud rehearsal: NOT PERFORMED (awaits external infra/keys + explicit scope).
Live planner experiment: NOT AUTHORIZED. Candidate adoption / production
self-improvement / autonomous policy change: NOT AUTHORIZED. Autonomous learning: NOT
DEMONSTRATED.
