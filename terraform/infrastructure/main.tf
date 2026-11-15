# BytePlus B-EXT-1 — infrastructure root: main.tf (handoff gate + validation)
#
# AC-8 enforcement (offline): Root B fails closed unless the A->B handoff gate
# is satisfied. This is a config-level guard: bootstrap_complete must be true
# and handoff_schema_version must be the agreed value, otherwise the run is
# NOT_TESTABLE (validate/plan aborts on the explicit condition). This does NOT
# substitute for the superior out-of-band safeguards (AC-4/AC-8: 0600 bundle,
# checksum, source provenance); it is the last line of defense in-code.
locals {
  handoff_ok = var.bootstrap_complete && var.handoff_schema_version == 1
}

check "bootstrap_handoff_gate" {
  assert {
    condition     = local.handoff_ok
    error_message = "Root B FAIL-CLOSED: bootstrap_complete must be true and handoff_schema_version must be 1 (identity names from Root A handoff, AC-8)."
  }
}

output "handoff_interface_received" {
  value = {
    bootstrap_complete     = var.bootstrap_complete
    handoff_schema_version = var.handoff_schema_version
    op_deploy_user         = var.op_deploy_user
    witness_service_user   = var.witness_service_user
    verifier_user          = var.verifier_user
    account_id             = var.account_id
  }
  description = "Echo of the Root A -> Root B identity handoff names Root B consumed (names only)."
}
