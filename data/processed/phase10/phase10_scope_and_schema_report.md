# Phase 10 Scope and Schema Report

Generated before evaluation experiments. **No Phase 4–9 outputs were modified during inspection.**

## Available datasets (read-only)

| Path | Role |
| --- | --- |
| `data/processed/phase6/` | Canonical observations, ratios, temporal, peers, quality |
| `data/processed/phase7/` | Peer anomaly results (primary n≥4), sensitivity n=3/4/5, figures |
| `data/processed/phase8/` | Cross-statement R1–R6 results |
| `data/processed/phase9/` | Unified findings, explanations, evidence, relationships |
| `data/metadata/phase5_dataset_quality_summary.md` | Collection/extraction/spot-check (15/16) |

## Actual algorithms and primary parameters

### Phase 7 (`scripts/peer_anomaly/`)

- Leave-one-out peer scoring; full group min size default **4** (`DEFAULT_MIN_PEER_GROUP_SIZE`).
- LOO requires ≥2 peers to score.
- Thresholds (`statistics.py`): Z **2.0**, Modified Z **3.5**, IQR multiplier **1.5**.
- Metrics: 8 primary ratios (margins, liquidity, leverage, turnover, OCF/PAT).
- Existing sensitivity file: `phase7/peer_size_sensitivity.csv` for n∈{3,4,5} only.

### Phase 8 (`scripts/cross_statement/`)

- R1: PAT/OCF growth ±20% opposite; |g|≥35% escalate.
- R2/R3: growth ≥30% and gap ≥25% (gap ≥50% escalate).
- R4: borrowings vs finance-cost opposite moves (20–40%).
- R5: insufficient (no PPE/depreciation in Phase 6).
- R6: identity abs ≤ PKR 1000 or rel ≤ 0.5%.

### Phase 9 (`scripts/evidence_explanations/`)

- Deterministic templates; concept-map relationships; no LLM facts.
- 6 related / 18 potentially_related pairs recorded.

## Existing evaluation already completed

- Phase 7 synthetic 8/8; Phase 8 synthetic 18/18; Phase 9 synthetic 13/13 + 9/9 validation.
- Phase 8 59/59 flagged calcs recomputed; Phase 9 0 evidence-value mismatches.
- Phase 7 peer-size sensitivity n=3–5 (not n=6; no threshold-grid Jaccard).

## Limitations (inherited)

- No fraud ground truth → no P/R/F1/ROC claims.
- R5 blocked; relationship matching heuristic; unusualness ≠ fraud.
- Phase 5 spot-check 15/16; automated consistency ≠ full manual PDF verification.

## Proposed Phase 10 experiments (feasible with data)

| ID | Experiment | Feasible? |
| --- | --- | --- |
| A1 | Peer min-size 3/4/5/6 + Jaccard | Yes (re-run engine → phase10 only) |
| A2 | Threshold sensitivity (documented alts) | Yes |
| A3 | Method agreement | Yes (from baseline + alts) |
| A4 | Flag-set Jaccard stability | Yes |
| B1–B4 | Phase 8 threshold/history/basis/R5–R6 | Yes (in-memory; no P8 overwrite) |
| C1–C5 | Explanation audits | Yes (against P6–P9) |
| D | Data/provenance quality | Yes (metadata + P6 quality) |
| E | Reproducibility + source hashes | Yes (hash + controlled re-runs) |

**Not feasible:** fraud-labeled precision/recall; visual page-by-page PDF verification of all page refs; fabricating PPE for R5.
