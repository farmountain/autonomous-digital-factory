# BytePlus B-EXT-1 — Infrastructure root variables.
# Credentials are NEVER committed (empty default keeps offline validate green).
variable "region" {
  type        = string
  description = "BytePlus region; ADF trust plane in Johor ap-southeast-1."
  default     = "ap-southeast-1"
}

variable "project" {
  type        = string
  description = "Deployment prefix; namespaces resources."
  default     = "adf-bext1"
}

# Fail-closed: no default. Machine A + B share one public NAT egress; the SG
# allow-lists that shared egress and does NOT claim node separation.
variable "shared_egress_cidr" {
  type        = string
  description = "Shared Machine A+B public NAT egress HTTPS source CIDR (narrow; fail-closed, no default; NOT node-separation)."
  validation {
    condition     = can(cidrhost(var.shared_egress_cidr, 0)) ? (tonumber(split("/", var.shared_egress_cidr)[1]) >= 9) : false
    error_message = "shared_egress_cidr must be a valid narrow CIDR (IPv4 /9-/32 or IPv6 /9-/128); /0-/8 (both families) and invalid CIDRs are rejected."
  }
  validation {
    condition     = can(cidrhost(var.shared_egress_cidr, 0))
    error_message = "shared_egress_cidr is not a valid IP network/CIDR."
  }
}

# Compute + image
variable "compute_instance_type" {
  type    = string
  default = "ecs.g1.large"
}
variable "ecs_image_name" {
  type    = string
  default = "adf-witness-image"
}

# TOS evidence buckets (all WORM)
variable "tos_regions" {
  type    = list(string)
  default = ["adf-raw-evidence", "adf-witness-events", "adf-sealed-results", "adf-audit-logs", "adf-recovery"]
}

# From the Root A -> Root B handoff (identity NAMES only, never credentials).
# Fail-closed: each is required to be a non-empty name agreed in the handoff.
variable "op_deploy_user" {
  type        = string
  default     = "adf-op-deploy"
  description = "op/deploy identity name (from Root A handoff)."
}
variable "witness_service_user" {
  type        = string
  default     = "adf-witness-svc"
  description = "publish-only witness identity name (from Root A handoff)."
}
variable "verifier_user" {
  type        = string
  default     = "adf-verifier"
  description = "verifier identity name, Machine B custody (from Root A handoff)."
}
variable "handoff_schema_version" {
  type        = number
  default     = 1
  description = "A->B handoff bundle schema version (Root B fails closed on unknown version)."
}
variable "bootstrap_complete" {
  type        = bool
  default     = false
  description = "Must be true before Root B runs; fail-closed on false (handoff gate, AC-8)."
}
variable "account_id" {
  type        = string
  description = "BytePlus account id (from Root A handoff / STS 3000531536). Required, no default."
}

# Cost ceiling + provider credentials (never committed)
variable "monthly_budget_sgd" {
  type    = number
  default = 50
}
variable "tf_state_bucket" {
  type    = string
  default = "adf-tf-state"
}
variable "byteplus_access_key" {
  type      = string
  default   = ""
  sensitive = true
}
variable "byteplus_secret_key" {
  type      = string
  default   = ""
  sensitive = true
}
