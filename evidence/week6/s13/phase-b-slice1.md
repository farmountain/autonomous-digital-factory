# Phase B — slice 1 record: external witness SERVICE + two-person protected hosting

Commit: per record. Docs + code: external witness service (real localhost HTTP,
stdlib only), two-person protected hosting validated by the I3 protected-Git hook
(single key rejected / two keys accepted / force denied).

## External witness service (real, synthetic-only)

- src/adf/control/witness_service.py: a standalone ThreadingHTTPServer exposing
  /publish (append-only, returns index), /rewrite (denyNonFastForwards -> refused),
  /shortfall?n= (published count + shortfall), /witnessed (count). Client is
  publish-only: no rewrite/force path.
- tests/test_phase_b_witness_service.py: real localhost HTTP round-trips — append-only
  counting, shortfall detection vs declared schedule, rewrite denial (value unchanged
  at the published index), and true client/server separation over the socket.

## Two-person protected hosting

- Already provisioned and validated: a real bare repo with receive.denyNonFastForwards
  and a pre-receive hook requiring two DISTINCT signing keys (I3 tests): single key
  rejected, two keys accepted, force push denied, clean-clone independent verification.

## Separation of authority (Phase B record)

- This slice exercises the enforcement MECHANICS on local infrastructure with
  synthetic requests. It does NOT deploy a third-party hosted witness, real two-person
  credentials on an external protected branch, or provider signing keys — those require
  the external environment/credentials and a separate deployment GO.
- Live planner calls and any self-improvement loop remain NOT AUTHORIZED; candidate
  adoption, production policy modification and autonomous-learning claims remain NOT
  AUTHORIZED / NOT DEMONSTRATED.
