# Incident response

Severity mapping with unknown signals defaulting to SEV-3 (never silently SEV-4).
Containment requires an explicit authorizer, refuses evidence-destroying actions
and records credential revocation. Postmortems require timeline, root cause,
corrective actions and owner.

Three exercises are committed with verified audit chains: secret leakage,
deployment failure, infinite replanning. They are scripted scenarios, not live
operator drills.

Evidence: src/adf/incident/, docs/runbooks/, evidence/week5/incidents/.
