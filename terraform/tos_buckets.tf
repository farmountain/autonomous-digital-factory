# BytePlus B-EXT-1 — TOS evidence buckets (all WORM)
#
# Five small buckets per the design. Bucket creation, encryption and policy are
# Terraform-managed where the provider supports them. WORM RETENTION ON THE
# BUCKETS IS NOT a Terraform resource in the byteplus provider (verified: no
# dedicated WORM/retention resource in the 193-resource schema, and 0 in
# bytepluscc) — it is enforced at deployment acceptance via the TOS retention
# API and validated by the B-EXT-1 acceptance tests, NOT silently configured.

resource "byteplus_tos_bucket" "evidence" {
  for_each = toset(var.tos_regions)

  bucket_name   = each.value
  storage_class = "STANDARD"
  # private by default; access controlled via bucket policy / IAM, not public
}

resource "byteplus_tos_bucket_encryption" "evidence" {
  for_each = toset(var.tos_regions)

  bucket_name = byteplus_tos_bucket.evidence[each.value].bucket_name
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256" # or KMS via custom key when key custody lands
    }
  }
}

# WORM: applied via the TOS retention API by the deployment script (adapter),
# because the Terraform provider exposes no retention resource. This is the
# documented "unsupported -> API/SDK adapter" path.
# (The adapter call is declared and validated by ci/validation, not hidden.)
