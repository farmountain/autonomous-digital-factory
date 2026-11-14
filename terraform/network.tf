# BytePlus B-EXT-1 — network (VPC, subnet, security group)
#
# Minimal private-but-reachable network for the witness service in Johor.
# Uses the verified legacy byteplus provider resources.
#
# SG TRUST MODEL (per frozen B-EXT-1 decision, 2026-11-14):
#   Machine A (orchestrator) and Machine B (verifier) share a single public
#   NAT egress (179.239.25.141). BytePlus therefore CANNOT distinguish the two
#   nodes by public source IP, and we MUST NOT fake two-machine isolation with
#   two identical /32 rules. The SG allow-lists the shared NAT egress only and
#   does NOT claim to separate A from B. Node/session separation is enforced at
#   the APPLICATION layer (independent client identity + keys + mutual auth +
#   Witness signature verification), not by the SG. No public admin ingress.

resource "byteplus_vpc" "b_ext_1" {
  vpc_name   = "${var.project}-vpc"
  cidr_block = "10.0.0.0/16"
}

resource "byteplus_subnet" "witness_svc" {
  subnet_name = "${var.project}-witness-subnet"
  cidr_block  = "10.0.1.0/24"
  vpc_id      = byteplus_vpc.b_ext_1.id
  zone_id     = "ap-southeast-1a"
}

resource "byteplus_security_group" "witness_svc" {
  vpc_id              = byteplus_vpc.b_ext_1.id
  security_group_name = "${var.project}-witness-sg"
}

# HTTPS ingress from the shared NAT egress (A and B share it; the SG does NOT
# pretend to separate them). Node separation is application-layer.
resource "byteplus_security_group_rule" "https_ingress_shared_egress" {
  security_group_id = byteplus_security_group.witness_svc.id
  direction         = "ingress"
  protocol          = "tcp"
  port_start        = 443
  port_end          = 443
  cidr_ip           = var.shared_egress_cidr # shared A+B NAT egress; not node-separation
}
