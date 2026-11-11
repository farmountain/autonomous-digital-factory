# Deployment and rollback

Release = Q and S and T and E and A and R. Passing gates require evidence
references; authorization binds artifact digest, environment, scope and policy
version; release identity must be a service identity. Artifact identity is a
digest over the file manifest.

Canary admits no promotion below the sample minimum and halts on a breach.
Rollback refuses destructive migrations, requires in-flight work to be
acknowledged, and lists irreversible external effects without claiming they were
undone.

No real deployment, canary scrape or executed rollback: policy checks only.

Evidence: src/adf/deployment/, tests/test_release.py.
