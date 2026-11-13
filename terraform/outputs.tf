# BytePlus B-EXT-1 — outputs (for the plan review and downstream tooling)
output "vpc_id" {
  value       = byteplus_vpc.b_ext_1.id
  description = "B-EXT-1 VPC (Johor, ap-southeast-1)."
}

output "witness_sg_id" {
  value       = byteplus_security_group.witness_svc.id
  description = "Witness security group (HTTPS from Machine A and Machine B only)."
}

output "evidence_buckets" {
  value       = sort([for b in byteplus_tos_bucket.evidence : b.bucket_name])
  description = "Five TOS evidence buckets (WORM applied via adapter at deployment)."
}

output "witness_service_user" {
  value       = byteplus_iam_user.witness_service.id
  description = "Dedicated witness identity (publish-only)."
}
