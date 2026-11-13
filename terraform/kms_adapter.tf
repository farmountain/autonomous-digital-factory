# BytePlus B-EXT-1 — KMS adapter (NOT Terraform-managed — explicit API/SDK path)
#
# VERIFIED FINDING: the legacy byteplus provider (193 resources) exposes ZERO
# KMS resources, and bytepluscc exposes none either. Therefore the K1..K4
# asymmetric keys CANNOT be created via Terraform. Per the architecture rule
# "unsupported operations have explicit API/SDK adapters, not hidden manual
# configuration", the key material is created and sign/verify is exercised via
# the BytePlus KMS open API (AsymmetricSign/AsymmetricVerify) by a deployment
# script, OUTSIDE Terraform. Terraform only declares the intended keys here as
# a documented contract so the plan-validation suite can assert they are
# expected and are NOT silently claimed Terraform-managed.
#
# K1 witness event signing        -> RSA_3072 SIGN_VERIFY (soft)
# K2 two-person authorization     -> RSA_3072 SIGN_VERIFY (split custody)
# K3 evidence manifest signing    -> RSA_3072 SIGN_VERIFY
# K4 verifier trust anchor        -> EC_P384 SIGN_VERIFY
#
# Key custody separation: K4 must NOT be modifiable by the identity that
# controls the witness producer (K1). That separation is enforced in the KMS
# key policy / IAM delegation, declared here as a validation invariant, and
# validated at deployment acceptance — it is not achievable via a Terraform
# resource because no KMS resource exists.

locals {
  kms_keys = {
    k1 = { spec = "RSA_3072", usage = "SIGN_VERIFY", owner = "witness" }
    k2 = { spec = "RSA_3072", usage = "SIGN_VERIFY", owner = "authorization" }
    k3 = { spec = "RSA_3072", usage = "SIGN_VERIFY", owner = "sealing" }
    k4 = { spec = "EC_P384", usage = "SIGN_VERIFY", owner = "verifier" }
  }

  # invariant: witnesses must not control the verifier trust anchor (K4)
  k4_witness_isolation = "K4 verifier key must not be operated by the witness identity"
}

# Output the key contract so a plan-review can see the intended asymmetric keys
# even though Terraform does not provision them.
output "kms_key_contract" {
  value = {
    for id, k in local.kms_keys :
    id => "key ${id} (${k.spec}, ${k.usage}) owner=${k.owner}"
  }
  description = "Declared K1..K4 key contract. Provisioned via BytePlus KMS API adapter, not Terraform."
}
