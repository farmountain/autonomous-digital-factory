# BytePlus B-EXT-1 — IAM (separate operational identities)
#
# The identity and permission provisioning for the three B-EXT-1 identities
# (op/deploy, witness-service, verifier) lives in identities.tf, which is the
# single source of truth:
#   - op/deploy     : runs Terraform + adapters, owns the state backend
#   - witness-service : publish-only to witness/raw evidence, deny delete +
#                       retention-weaken
#   - verifier      : read-only evidence + K4 trust anchor, no writes, on
#                     Machine B custody
#
# Root is never used for routine workloads; only the owner creates identities.
# Policy-document format follows the official byteplus provider example
# ({"Statement":[{Effect,Action,Resource}]}); exact Single action strings are
# confirmed against the BytePlus IAM console at apply (boundary-A discipline).
