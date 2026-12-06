# Detection Engine Audit

Inspection of peer-relative, cross-statement, and historical detection as implemented today.

---

## A. Peer-relative detection (Phase 7)

### Status

**Implemented and executable** on Phase 6 ratios. **Not** the Phase 13 expanded+canonical engine.

### Algorithm (exact)

1. Filter ratios: primary set of 8; `period_designation=current`; `currency=PKR`; `calculation_status=available`; `peer_sector ∈ {cement, textile_composite}`.
2. Group by `(peer_sector, financial_year, reporting_basis, ratio_name, currency)`.
3. Require group size ≥ 4 (default).
4. Leave-one-out peer values; require ≥2 LOO peers.
5. Score with:
   - Z-score threshold **2.0**
   - Modified Z (MAD) threshold **3.5** (Iglewicz & Hoaglin constant 0.6745)
   - IQR fences with multiplier **1.5**
6. `is_anomaly=yes` if any method flags and detection_status=anomaly.

Key modules: `scripts/peer_anomaly/comparability.py`, `statistics.py`, `detect.py`, `run_phase7_peer_anomaly.py`.

### Outputs (stored)

| Metric | Value |
| --- | ---: |
| Companies evaluated | 14 |
| Peer groups | 104 |
| Observations scored | 472 |
| Anomalies | 144 (~30.5% of scored) |
| Exclusions | 592 |

### What works correctly

- Real data path (not synthetic merged into real results)
- No imputation
- Basis / year / currency separation
- Provenance IDs attached for Phase 9
- Explicit small-n false-positive warning in summary

### Limitations / incorrect for Phase 13 claims

- Does **not** load `peer_groups.csv` despite methodology references
- Does **not** read canonical readiness
- Only two sectors; expansion industries excluded by design
- `min_group_size=4` with LOO n≈3 is statistically fragile; Phase 10 Jaccard vs n=6 collapses (~0.04)
- High flag rate without ground-truth labels → exploratory unusualness only
- Direction of anomaly reported via signed scores but not a calibrated severity

### Defensibility for ~34 companies

**Not currently defensible** as a multi-industry peer study: stored run covers 14 firms in 2 sectors. Even after rewiring expanded data, many industries have &lt;3 peers (canonical peer-Excluded) and must be skipped.

---

## B. Cross-statement detection (Phase 8)

### Status

**Partially implemented** rule engine on Phase 6 observations.

### Rules

| Rule | Relationship | Logic summary |
| --- | --- | --- |
| R1 | PAT vs OCF | Opposite YoY growth; gates ~20%/35% |
| R2 | Revenue vs receivables | Receivables growth outpaces revenue; gates ~30%/25%/50% |
| R3 | Inventory vs COS | Same pattern |
| R4 | Borrowings vs finance cost | Opposite movement gates ~20–40% |
| R5 | PPE / depreciation / disposals | **Placeholder** — metrics absent → always insufficient |
| R6 | Assets vs liabilities+equity | Identity tolerance abs≤1000 PKR or rel≤0.5%; ≥2% → detected |

YoY growth: `(current - prior) / abs(prior)`; prior must be same company/year-1/same reporting basis.

### Outputs (stored)

| Metric | Value |
| --- | ---: |
| Companies with inputs | 17 |
| Result rows | 600 |
| Flagged (potential+detected) | 59 |
| R5 detections | 0 |

### What works correctly

- Same-basis alignment for YoY
- PKR + current + available filters
- Missing required metrics → exclusion / insufficient_evidence (not fabricated)
- Independence from Phase 7 scores documented

### Problems

- Thresholds are **heuristic**, not calibrated or statistically justified for PSX
- R5 is non-functional (honest stub, but incomplete vs research examples about capex/PPE)
- Rule catalog ≠ canonical Phase 13 `CROSS_PAIRS` (8 statement-linkage pairs from readiness Audit A)
- No industry non-applicable metric taxonomy in engine (banking/power inventory exceptions exist only in readiness scripts)
- Does not gate on `participate_cross_statement`
- Not run on expanded 34

### Misleading financial logic risks

- Opposite growth of PAT and OCF is **not** proof of fraud; code templates correctly say so, but UI branding elsewhere may not
- R6 absolute 1000 PKR tolerance is tiny relative to company scale if values are in thousands/millions inconsistently — depends on Phase 6 unit normalization quality (**partially verified** via unit inference work; residual unit_unknown cases exist)

---

## C. Historical / temporal anomaly detection

### Status

**Not implemented** as an anomaly detector.

### What exists instead

1. **`temporal_metrics.csv` (Phase 6):** YoY absolute and percent changes for metrics/ratios when consecutive same-basis years exist. Feature preparation only.
2. **Phase 7 context columns:** Attach temporal context to peer findings; **do not decide** anomaly.
3. **Phase 8 YoY:** Uses consecutive years inside cross-statement rules (relationship focus, not pure temporal outlier).
4. **Readiness historical class:** Ready ≥3 consecutive usable years; Partial = 2; participate = Ready∪Partial (25 companies). Labels only.
5. **`temporal_checker.py`:** Flags stale period citations in **report text/news** for POC fictional companies — **not** PSX financial temporal anomaly detection.

### Missing components for RO3

- Company-level time-series outlier / structural-break detection on ratios or levels
- Explicit refusal to treat non-consecutive years as consecutive (readiness uses consecutive logic; a future detector must reuse it)
- Distinction between normal business variation and unusual change (needs method + justification)
- Output artifact analogous to `peer_anomaly_results.csv`

---

## D. Algorithm inventory summary

| Capability | Algorithm today | Input | Canonical gate | Expanded 34 | Ready for Phase 13 reuse? |
| --- | --- | --- | --- | --- | --- |
| Peer | LOO Z / mod-Z / IQR | Phase 6 ratios | No | No | **Reuse with rewiring + gates + sector generalization** |
| Cross | R1–R6 heuristics | Phase 6 obs | No | No | **Reuse/adapt; align pair catalog; fix R5 or drop** |
| Historical | None | temporal_metrics only | Labels only | Labels only | **Must build new** |

---

## E. Scoring / classification (cross-cutting)

Present:

- Binary / multi-method anomaly flags (P7)
- `potential_inconsistency` vs `detected_inconsistency` + qualitative severity in P8
- Method-agreement counts
- Phase 9 intentionally blank `fraud_score`

Absent / unjustified:

- Calibrated confidence
- Company-level anomaly priority score
- Deduplication across engines beyond Phase 9 “related” pairing
- Cross-company network relationships (Enterprise graph is unrelated demo)
