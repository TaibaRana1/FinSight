# 9. Independent Validation Report

## Fixture scenarios (hand-designed)

| Scenario | Expected | Result |
|---|---|---|
| Ordinary ~10% revenue growth | NORMAL | Pass |
| +200% with no history | INSUFFICIENT_HISTORY (not ANOMALOUS) | Pass |
| Extreme revenue spike vs stable history | WATCH/ANOMALOUS | Pass |
| Sharp revenue decline vs stable history | WATCH/ANOMALOUS | Pass |
| Finance-cost spike | WATCH/ANOMALOUS | Pass |
| Zero prior / negative OP paths | Evaluable via abs_change | Pass |
| Short series (1 prior) | INSUFFICIENT_HISTORY | Pass |
| Thin history extreme (2 priors) | Cap at WATCH | Pass |
| Volatile inventory within own band | NORMAL | Pass |
| Rejected Phase 1 status | NOT_EVALUABLE | Pass |

## Freeze integrity

SHA256 of all Phase 1 derived files verified before/after Phase 2 detection — unchanged.

## Live Tier A sanity

- 442/442 assessed
- ANOMALOUS (25) ≪ NORMAL+INSUFFICIENT (370)
- Revenue: 0 ANOMALOUS despite some large percentages historically present in Phase 1
