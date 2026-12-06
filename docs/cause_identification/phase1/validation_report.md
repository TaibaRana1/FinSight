# 8. Validation Report

## Stage B input validation

| Check | Result |
|---|---|
| File present | `data/processed/phase15_dataset_remediation/stage_b/corrected_observations.csv` |
| Row count | **8,154** (matches readiness audit expectation) |
| Current / comparative split | 4,091 / 4,063 |
| Phase 1 metrics present in Stage B | All 15 supported canons present |
| Unsupported canons not fabricated | trade_payables, selling_expenses, total_debt |

## Calculation validation

1. **Unit tests** with hand-calculated fixtures (positive, negative, zero prior, negative OCF, incompatible basis, gaps).
2. **Integration hand-check** KOHC revenue 2021→2022 against independently computed absolute and percentage change.
3. **Traceability** — sampled change records always carry Stage B observation IDs.

## Isolation validation

- Stage B CSV not modified
- CCAI Phase 1–2 regression: **38 tests OK**
- No writes under frozen CCAI research artefact prefixes

## Issues discovered (reported, not silently fixed)

1. Original `unit` labels are often `thousand` while `analysis_value_pkr` is absolute PKR. Engine compares analysis field only and discloses original units in `source_reference`.
2. Metric gaps on Tier A tracks (e.g. KOHC missing admin expenses / trade receivables; FCCL/MLCF/SFL missing long-term borrowings on default track) — handled via metric-level eligibility.
