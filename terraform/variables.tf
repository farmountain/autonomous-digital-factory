# BytePlus B-EXT-1 — variables (no secrets; expected values documented)
#
# Variables are intentionally narrow for the minimal B-EXT-1 pilot. Future B-EXT
# gates can widen them; nothing here pre-provisions future-gate resources.

variable "region" {
  type        = string
  description = "BytePlus region; ADF trust plane lives in Johor ap-southeast-1."
  default     = "ap-southeast-1"
}

variable "project" {
  type        = string
  description = "Deployment prefix; keeps resources namespaced and auditable."
  default     = "adf-bext1"
}

# ---- Network allow-list (no secret; REQUIRED narrow shared-egress CIDR) ----
# Fail-closed: no default. Machine A (orchestrator) and Machine B (verifier)
# share a single public NAT egress; the SG allow-lists that shared egress and
# does NOT claim to separate the two nodes (they are indistinguishable by
# public source IP). Broad / empty CIDR must fail; node separation is delegated
# to the application layer (independent client identity + keys + Witness), NOT
# to the SG. /0-/8 (IPv4 and IPv6) and invalid CIDRs are rejected; valid
# host/prefix ranges (IPv4 /9-/32, IPv6 /9-/128) are accepted.
variable "shared_egress_cidr" {
  type        = string
  description = "Shared Machine A+B public NAT egress HTTPS source CIDR (narrow; fail-closed, no default; NOT node-separation)."
  validation {
    # Conditional form: guards the split() index from malformed input (&& in
    # Terraform does NOT short-circuit, so a missing "/" would throw instead of
    # yielding false). can() -> valid; prefix >= 9 accepts IPv4 /9-/32, IPv6
    # /9-/128; /0-/8 both families and invalid CIDRs rejected.
    condition     = can(cidrhost(var.shared_egress_cidr, 0)) ? (tonumber(split("/", var.shared_egress_cidr)[1]) >= 9) : false
    error_message = "shared_egress_cidr must be a valid narrow CIDR (IPv4 /9-/32 or IPv6 /9-/128); /0-/8 (both families) and invalid CIDRs are rejected."
  }
  validation {
    condition     = can(cidrhost(var.shared_egress_cidr, 0))
    error_message = "shared_egress_cidr is not a valid IP network/CIDR."
  }
}

# ---- Compute (minimal, low-uptime) ----
variable "compute_instance_type" {
  type        = string
  description = "Small, low-uptime ECS type for the witness service."
  default     = "ecs.g1.large" # indicative; exact type confirmed at provisioning
}

# ---- ECS image (verified against provider data source; single quoted name) ----
variable "ecs_image_name" {
  type        = string
  description = "Immutable, pinned ECS image name to run the witness service."
  default     = "adf-witness-image" # deployment-grade image; content-address pinned
}


# ---- TOS evidence buckets (all WORM) ----
variable "tos_regions" {
  type        = list(string)
  description = "TOS bucket names for the B-EXT-1 evidence plane."
  default = [
    "adf-raw-evidence",
    "adf-witness-events",
    "adf-sealed-results",
    "adf-audit-logs",
    "adf-recovery",
  ]
}

# ---- IAM (separate operational identities) ----
variable "witness_service_user" {
  type        = string
  default     = "adf-witness-svc"
  description = "Dedicated identity the witness service runs as (publish-only)."
}

variable "op_deploy_user" {
  type        = string
  default     = "adf-op-deploy"
  description = "Deployment operator identity (runs Terraform + adapters, owns state)."
}

variable "verifier_user" {
  type        = string
  default     = "adf-verifier"
  description = "Independent verifier identity (Machine B custody; read-only evidence + K4)."
}

# ---- Provider credentials (NEVER committed; empty default for offline validate) ----
variable "byteplus_access_key" {
  type        = string
  description = "BytePlus access key, supplied by the operator at apply; never committed."
  default     = ""
  sensitive   = true
}

variable "byteplus_secret_key" {
  type        = string
  description = "BytePlus secret key, supplied by the operator at apply; never committed."
  default     = ""
  sensitive   = true
}

# ---- Cost ceiling (HARD) ----
variable "monthly_budget_sgd" {
  type        = number
  description = "Hard monthly pilot ceiling (SGD). NOT an open-ended commitment."
  default     = 50
}

# ---- IAM account (the account id is inserted at provisioning; never committed) ----
variable "account_id" {
  type        = string
  description = "BytePlus account id, supplied by the operator at apply (never committed)."
}

# ---- State isolation ----
variable "tf_state_bucket" {
  type        = string
  default     = "adf-tf-state"
  description = "Separate bucket for Terraform state — isolated from evidence buckets."
}
