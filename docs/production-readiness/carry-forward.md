# Week 5 carry-forward register

Five items, each with an acceptance criterion. None reopens Week 5; each is
scheduled work for Week 6 or later.

| ID | Priority | Item | Acceptance criterion |
|---|---|---|---|
| CF-01 | 1 | PostgreSQL RLS and checkpoint tenant isolation | RLS tests executed against a live server incl. FORCE ROW LEVEL SECURITY; checkpoint store scoped by tenant; cross-tenant read denied through a real adapter |
| CF-02 | 2 | SBOM, artifact provenance, staging canary and rollback | SBOM generated and attached; digest verified against the tested artifact; canary halted on injected failure; rollback executed and verified |
| CF-03 | 3 | OTLP exporter and Collector pipeline | spans exported to a running collector; cross-process propagation observed; alerts evaluated against generated failures |
| CF-04 | 4 | Durable usage-event ledger | usage events idempotent; attributed to tenant/workflow/task/agent/provider; estimated cost distinguished from reconciled billing |
| CF-05 | 5 | External audit trust anchor | independent signing/checkpoint authority; protected checkpoints; whole-chain rewrite detected |

## Sequencing constraint

CF-01 must precede any shared-memory work: Week 6 evaluation and learning state
must not become the first multi-tenant store. Until CF-01 lands, Week 6 memory is
single-tenant and isolated.

CF-02 to CF-05 do not block Week 6 experiments but block production approval.
