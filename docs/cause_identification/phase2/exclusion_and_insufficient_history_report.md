# 8. Exclusion and Insufficient-History Report

## Phase 2 classifications

| Class | Count | Share of 442 |
|---|---:|---:|
| INSUFFICIENT_HISTORY | 225 | 50.9% |
| NORMAL | 145 | 32.8% |
| WATCH | 47 | 10.6% |
| ANOMALOUS | 25 | 5.7% |
| NOT_EVALUABLE | 0 | 0.0% |

## Why so many INSUFFICIENT_HISTORY?

Each metric series’ earliest YoY pairs have &lt;2 prior change observations. With ~4 pairs per series and 15 metrics × 8 companies (with metric gaps), roughly half the records cannot support robust historical MAD yet. This is reported honestly — not forced into NORMAL/ANOMALOUS.

## NOT_EVALUABLE

None in the frozen Phase 1 set (all 442 had evaluable calculation statuses OK / OK_NEGATIVE_PRIOR).

## Artifact

`data/cause_identification/phase2/exclusions_and_insufficient.json`
