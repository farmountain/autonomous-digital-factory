# BytePlus B-EXT-1 — infrastructure root: TOS evidence buckets (WORM via adapter)
#
# Five buckets per the design. Bucket creation, encryption and policy are
# Terraform-managed where the provider supports them. WORM RETENTION is NOT a
# Terraform resource in the byteplus provider — enforced at deployment
# acceptance via the TOS retention API (adapter), validated by acceptance tests.

resource "byteplus_tos_bucket" "evidence" {
  for_each      = toset(var.tos_regions)
  bucket_name   = each.value
  storage_class = "STANDARD"
  # private by default; access controlled via bucket policy / IAM, not public
}

resource "byteplus_tos_bucket_encryption" "evidence" {
  for_each    = toset(var.tos_regions)
  bucket_name = byteplus_tos_bucket.evidence[each.value].bucket_name
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
