# 7. Financial Change Results

**Source:** `data/cause_identification/phase1/financial_change_results.json` / `financial_changes.csv`

| Measure | Count |
|---|---:|
| Comparable YoY change records | **442** |
| `calculation_status = OK` | 348 |
| `calculation_status = OK_NEGATIVE_PRIOR` | 94 |
| Zero-prior absolute-only | 0 in this Tier A run |

Every record includes `previous_observation_id` and `current_observation_id` pointing at Stage B.

## Independent hand-check (KOHC revenue FY2021→FY2022)

| Field | Value |
|---|---|
| Previous | 24,057,375,992 |
| Current | 32,876,949,179 |
| Absolute | 8,819,573,187 |
| Percentage | 36.660…% |

Engine output matches the independent calculation (`test_kohc_revenue_hand_check`).

## Exclusions encountered while building Tier A series

| Reason | Count |
|---|---:|
| `non_current_period` (CMP rows touching Tier A phase-1 metrics) | 563 |
| `INCOMPATIBLE_BASIS` (other-basis rows for same company/metric) | 364 |
| `is_missing` | 2 |

These are **reported exclusions**, not silent drops without reason codes.
