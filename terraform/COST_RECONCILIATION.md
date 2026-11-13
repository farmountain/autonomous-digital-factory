# B-EXT-1 Deployment Readiness — cost reconciliation (offline, SGD)

Purpose: reconcile the reviewer's required resource-by-resource inventory against
the SGD 50 hard ceiling, including unexpected recurring charges. All values are
DESIGN ESTIMATES based on official BytePlus pricing where confirmed (KMS) and
indicative rates elsewhere — to be reconfirmed at provisioning. No charge is
incurred by this plan.

## Resource-by-resource inventory (mapped to the terraform/ profile)

| Component | Terraform resource(s) | Monthly driver | Est. (SGD) |
|---|---|---|---|
| Compute (witness) | byteplus_ecs_instance (small, low-uptime) | running hours | 8-20 |
| Network | byteplus_vpc + subnet + SG | fixed, minimal | ~1-2 |
| TOS evidence (5 buckets) | byteplus_tos_bucket (+encryption) | storage volume + retention growth | 1-5 |
| KMS (K1..K4 asymmetric) | NONE (adapter) | key-days + API calls | ~4-6 |
| Audit/logs | TOS log-analysis / adapter | ingestion, retention | 1-3 |
| Backup/recovery (adf-recovery) | byteplus_tos_bucket | recovery copies volume | 1-2 |
| Network egress (Machine A/B -> Johor) | egress | HTTPS data volume | 1-3 |
| State (adf-tf-state) | separate bucket | storage + versioning | <1 |

## Reconciliation against the SGD 50 ceiling

- Worst-case recurring envelope: ~21-41 SGD/month, reserving headroom.
- The ceiling MUST absorb unexpected recurring charges — the plan treats SGD 50
  as the TOTAL monthly cap (compute + KMS + storage + egress + audit + state),
  not just the initial Terraform inventory.
- Cost control mechanism in the profile: low-uptime / spot ECS (idle-stop), a
  small fixed bucket set (no unbounded growth), explicit KMS key-count (4 keys,
  API volume negligible at $0.15/10k), and short audit retention.
- The `monthly_budget_sgd = 50` variable is the enforcement hook; a plan-precheck
  sums the declared resource inventory against it before any apply (see README).
- Backup/recovery copies (adf-recovery) are counted in the ceiling; the machine-B
  recovery node uses existing hardware (no cloud compute for it in the pilot).

## Known-to-confirm-at-provisioning

- Exact ECS instance-type hourly rate (reference price-calculator/console).
- Exact TOS per-GB + request + egress rates (the public page did not expose them
  as machine-readable).
- KMS per-key/day and API rates are CONFIRMED: $0.033/key/day (~$1.02/key/month)
  and $0.15 per 10k asymmetric API calls (official doc, RSA_3072 example ~$1.17).
- Log/audit ingestion scaling beyond a small pilot.

## Boundary

This is a READINESS cost model for the offline review. It commits no budget and
incurs no charge. Real spend is reconciled against the SGD 50 ceiling only after
B-EXT-1 provisioning is explicitly authorized.
