# BytePlus B-EXT-1 — infrastructure root: KMS adapter contract (NOT Terraform-managed)
#
# VERIFIED: the legacy byteplus provider (193 resources) + bytepluscc expose ZERO
# KMS resources. So K1..K4 asymmetric keys CANNOT be created via Terraform. Per
# architecture rule "unsupported operations have explicit API/SDK adapters,
# not hidden manual config", key material + sign/verify are exercised via the
# BytePlus KMS open API (AsymmetricSign/AsymmetricVerify) by the deployment
# adapter, OUTSIDE Terraform. Terraform declares the intended keys here as a
# documented contract so the validation suite can assert they are expected and
# NOT silently claimed Terraform-managed.
#
# K1 witness event signing   -> RSA_3072 SIGN_VERIFY (soft)
# K2 two-person authorization -> RSA_3072 SIGN_VERIFY (split custody)
# K3 evidence manifest signing -> RSA_3072 SIGN_VERIFY
# K4 verifier trust anchor   -> EC_P384 SIGN_VERIFY

locals {
  kms_keys = {
    k1 = { spec = "RSA_3072", usage = "SIGN_VERIFY", owner = "witness" }
    k2 = { spec = "RSA_3072", usage = "SIGN_VERIFY", owner = "authorization" }
    k3 = { spec = "RSA_3072", usage = "SIGN_VERIFY", owner = "sealing" }
    k4 = { spec = "EC_P384", usage = "SIGN_VERIFY", owner = "verifier" }
  }
  k4_witness_isolation = "K4 verifier key must not be operated by the witness identity"
}

output "kms_key_contract" {
  value = {
    for id, k in local.kms_keys :
    id => "key ${id} (${k.spec}, ${k.usage}) owner=${k.owner}"
  }
  description = "Declared K1..K4 key contract. Provisioned via BytePlus KMS API adapter, not Terraform."
}
