# BytePlus B-EXT-1 — network (VPC, subnet, security group)
#
# Minimal private-but-reachable network for the witness service in Johor.
# Uses the verified legacy byteplus provider resources.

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

# Ingress HTTPS from Machine A (Singapore) + verifier only; no public admin.
resource "byteplus_security_group" "witness_svc" {
  vpc_id              = byteplus_vpc.b_ext_1.id
  security_group_name = "${var.project}-witness-sg"
}

resource "byteplus_security_group_rule" "https_ingress_machine_a" {
  security_group_id = byteplus_security_group.witness_svc.id
  direction         = "ingress"
  protocol          = "tcp"
  port_start        = 443
  port_end          = 443
  cidr_ip           = var.machine_a_cidr # Machine A (Singapore) HTTPS only
}

resource "byteplus_security_group_rule" "https_ingress_machine_b" {
  security_group_id = byteplus_security_group.witness_svc.id
  direction         = "ingress"
  protocol          = "tcp"
  port_start        = 443
  port_end          = 443
  cidr_ip           = var.machine_b_cidr # Machine B (verifier) HTTPS only
}
