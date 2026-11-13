"""B-EXT-1 Deployment Readiness — adapter package."""

# Adapters for the BytePlus operations that Terraform does NOT manage:
#   kms  -> asymmetric signing keys K1..K4
#   worm -> TOS WORM retention
#   audit-> audit-log export
# Each implements the base contract (desired/current/apply/verify/delete-guard/
# audit trail) and is offline-testable against a fake provider. They are first-
# class, versioned infrastructure components, not invisible post-Terraform scripts.
