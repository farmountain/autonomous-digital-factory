# Phase B — Stage 0: BytePlus capability validation + costed B-EXT-1 plan

Status: STAGE-0 RECORD (design/research only). Produced under the GO boundary
"===> authorize boundary" (session 2026-11-13): verify eligibility/Johor
availability, obtain exact TOS WORM/retention and KMS signing pricing, confirm
IAM and audit-export, and produce a costed B-EXT-1 deployment plan. No account
was created, no resource provisioned, no credential issued, no spend incurred.
This is capability VALIDATION for suitability — it is NOT a B-EXT-1 PASS.

Working assumptions adopted (from the session directive):
- BytePlus primary; Alibaba fallback; AWS demoted to fallback reference.
- Budget ceiling: provisional SGD 50/month for the B-EXT-1 pilot (hard ceiling).
- BytePlus root account: user-controlled; a separate operational identity for
  deployment. Root is NOT used for routine workloads.
- Machine B: separately administered (admin credentials and verifier trust
  config NOT held by Machine A's operator).

## 1. Account eligibility (confirmed from official docs)

BytePlus Account sign-up (docs.byteplus.com: Sign Up and Verify BytePlus
account) requires:
- Email (notifications), username (5-20 chars, letter-start), password.
- Account profile: type (personal or business), org name, contact full name,
  country/region of registration, address + postal code, phone (OTP-verified).
  Profile completion is a prerequisite for product ordering, credit limit and
  billing.
- Billing info: credit/debit card OR PayPal binding.

Real-name/KYC (docs: What identity verification is required):
- Full catalog access requires real-name registration.
- Business accounts typically need a valid business license + company details.
- Some regions/entity types cannot self-register (an individual user is not
  supported in some regions; some mainland entities cannot self-register for
  overseas services). If self-service fails, BytePlus directs to a business
  manager via the official contact form.

Stage-0 finding: a BUSINESS account (not personal) is the realistic path for
ADF's external trust plane; personal-account eligibility cannot be assumed and
is a risk item to confirm at account-creation time (which remains a later,
explicitly-authorized step).

## 2. Region (confirmed)

- BytePlus SEA compute/infra region is Asia Pacific (Johor), ap-southeast-1.
  Confirmed across: TOS (tos-ap-southeast-1.bytepluses.com), ModelArk
  (ark.ap-southeast), API Gateway (2 AZs documented), and VPC/Compute
  (3 AZs: ap-southeast-1a/b/c).
- The user's earlier correction stands: there is NO Singapore TOS region. ADF's
  external trust plane physically resides in Johor, Malaysia. Machine A
  (Singapore) connects to Johor over HTTPS. Regional, not Singapore data
  residency. Johor is acceptable for the initial external trust experiment with
  the geographic boundary explicitly documented.

## 3. TOS (evidence storage) — capability confirmed; exact pricing to be
   confirmed in console

Confirmed capabilities (docs): object versioning distributed architecture; WORM
(Configure Retention Policy) documented; multi-AZ redundancy in Johor; server-side
encryption incl. custom KMS keys; pay-as-you-go, no pre-purchase; lifecycle rules;
cross-region/same-region replication; log analysis via Torch Log Service.

B-EXT-1 bucket proposal (all WORM):
  adf-raw-evidence        original execution evidence
  adf-witness-events      PENDING/TAIL witness records
  adf-sealed-results      sealed experiment packages
  adf-audit-logs          storage + access logs (separate write perms)
  adf-recovery            recovery copies (separate credentials)

OPEN (must be validated at provisioning, NOT inferred from the WORM label):
- exact WORM retention modes and how privileged deletion is (or is not) blocked,
- account-level recovery guarantees,
- whether access logs can be exported to a SEPARATELY controlled destination
  (a B-EXT-1 acceptance item). The 7-day default Torch Log retention and
  configurable longer retention are documented.

Pricing: the English TOS billing pages render per-GB/per-request rates in a
console-access table that the public docs did not yield as machine-readable
numbers; exact TOS rates are confirmed in the BytePlus price/console at
provisioning time (BytePlus docs state actual costs are the values shown at
ordering). This is recorded as a Stage-0 submission point, not a blocker.

## 4. KMS — exact pricing CONFIRMED (official)

BytePlus KMS Pricing (docs.byteplus.com/en/docs/kms/BytePlus_KMS_Pricing):
- Key management fee: $0.033 USD per key per day. ~$0.99-1.02/key/month at
  30-31 days. Same price for all key types incl. asymmetric and HSM.
- Asymmetric key API call fee: $0.15 USD per 10,000 calls (covers CreateKey,
  GetPublicKey, AsymmetricSign, AsymmetricVerify). Symmetric (RSA_2048/AES) at
  $0.03/10k; management calls at $0.04/10k.
- Official worked example: an RSA_3072 key held 31 days + 10,000 sign calls =
  $1.023 key fee + $0.15 API = $1.173 total.

KMS capabilities (docs: Key, Key hosting, BYOK):
- Asymmetric keys RSA_2048 (ENCRYPT_DECRYPT + SIGN_VERIFY), RSA_3072, RSA_4096,
  EC_P256, EC_P384, EC_P521 (SIGN_VERIFY). SOFTWARE and HSM protection levels
  (HSM noted as "to be released").
- BYOK: import externally generated key material (PKCS#8 DER private key).
- All asymmetric SIGN_VERIFY specs listed as available in "All regions".

Mapping to the design (K1..K4):
  K1 witness event signing (Witness)   -> RSA_3072 or EC_P256 SIGN_VERIFY (soft)
  K2 two-person authorization          -> RSA_3072 SIGN_VERIFY, split custody
  K3 evidence manifest signing         -> RSA_3072 SIGN_VERIFY
  K4 verifier trust anchor             -> EC_P384/512 SIGN_VERIFY
Estimated 4 keys: ~4 x $1.00 = ~$4/key-month + negligible API volume for a pilot
(below $0.15/10k tier). Under SGD 50 ceiling comfortably.

IMPORTANT (unchanged, preserved): KMS asymmetric signing replaces the OFFLINE
HMAC mechanism for INTEGRITY under the key. Provider-issued receipts (B-EXT-3)
MUST still be signed by the actual execution provider, not by BytePlus KMS;
KMS provides key custody/verification compute, not provider identity/provenance.

## 5. Compute (witness + verifier) — mechanism confirmed; exact price in console

BytePlus ECS (docs): pay-as-you-go (second-level, hourly settlement) and
subscription; SPOT instances save up to ~80% vs on-demand, price fluctuates with
market, compute-only discount, second-level billing (worked example ~$0.2-0.8/hr
market). BytePlus docs: actual price confirmed in the ECS price-calculator at
ordering.

Stage-0 compute note: for the B-EXT-1 pilot a PIECEWISE / low-uptime model is
preferred, avoiding an always-on instance: use spot or small on-demand, stop
when idle, no committed high-availability topology before the witness test
passes. This is what keeps the pilot comfortably within the SGD 50 ceiling.

## 6. IAM and audit — partially established (open items now made explicit)

Confirmed: BytePlus IAM supports independent users, custom policies, and
cross-account trusted roles; docs recommend avoiding routine root operations.

Open (B-EXT-1 acceptance, listed as concrete validation tasks, not rejections):
- full account-wide management-event audit coverage matrix for BytePlus,
- proof storage access logs can be exported to a separately controlled
  destination,
- a retention policy an ordinary administrator cannot delete,
- a separate administrator who cannot change the verifier's trust root.

## 7. Costed B-EXT-1 pilot plan (within SGD 50/month ceiling)

Provisional monthly (low-uptime pilot, all SGD; USD reference per official
rates — rates are indicative and MUST be re-confirmed at provisioning):

  Compute (witness svc, small/spot, partial-month on) .. ~SGD 8-20
  Compute (verifier/recovery, low-uptime) ............ ~SGD 5-10
  TOS storage (5 small WORM buckets, low GB) .........  ~SGD 1-5   (rate from console)
  KMS (4 asymmetric keys + minimal API) ..............  ~SGD 6      (confirmed $0.033/key/day + $0.15/10k)
  Audit/logs (Torch Log, short retention) ............  ~SGD 1-3
  Network/HTTPS + misc .................................  ~SGD 2-5

  ESTIMATED TOTAL ...................................... ~SGD 23-49/month
  HARD CEILING .......................................... SGD 50/month

This stays within the ceiling ONLY on the low-uptime/spot assumption. The ceiling
is a hard cap: the pilot is designed so that worst-case spend is < SGD 50 and any
exposure beyond it requires stopping the workload (idle-stop / release), not a
new budget.

## 8. Stage-0 verdict (suitability, not B-EXT-1 PASS)

- Eligibility: business-account path confirmed; personal-account uncertainty is a
  recorded risk for the (later) account-creation step.
- Johor region: CONFIRMED real (TOS / compute 3-AZ / API GW). Geographic boundary
  acceptable and documented.
- TOS WORM/versioning/multi-AZ/SSE: capability confirmed; exact per-GB pricing and
  privileged-deletion semantics MUST be validated in console at provisioning.
- KMS asymmetric signing: CONFIRMED (RSA_3072/4096, EC_P256/384/521 SIGN_VERIFY,
  software/HSM); exact per-key and API pricing CONFIRMED.
- IAM + audit export: PARTIALLY established; three open auditing items listed.

STAGE-0 CONCLUSION: BytePlus is SUITABLE to design/deploy against for B-EXT-1,
subject to the recorded open items (exact WORM pricing, privileged-deletion
test, audit-export test, business-account confirmation). This does NOT pass
B-EXT-1. B-EXT-1 passes only after the actual external witness + evidence service
undergoes its acceptance tests (restart, concurrent writes, tamper, deletion
attempt, recovery, reconstruction from Machine B).

## 9. Governance unchanged

- No account, resource, credential, cost, or live execution created by this
  Stage-0 record.
- BytePlus root account creation, resource provisioning and any spend each
  require a further explicit per-gate GO.
- External deployment NOT AUTHORIZED; live execution NOT AUTHORIZED; adoption /
  policy NOT AUTHORIZED; learning NOT DEMONSTRATED. The offline B-Integration
  gate remains CLOSED at its offline PASS.
