# FinSight Methodology and Algorithms

This document describes the **implemented** Cross-Company Financial Anomaly Intelligence detectors in `scripts/`. It does not describe Enterprise transaction DBSCAN/risk engines except to note they are a separate product track.

**Notation.** For a peer leave-one-out sample \(\{x_i\}_{i=1}^{n}\), median \(m\), mean \(\bar{x}\), sample standard deviation \(s\), MAD \(\operatorname{median}_i(|x_i-m|)\).

---

## 1. Shared statistical toolkit

Implemented in `scripts/peer_anomaly/statistics.py`:

\[
Z = \frac{x - \bar{x}}{s},\quad |Z|\ge 2 \Rightarrow \text{flag}
\]

\[
M = 0.6745\cdot\frac{x-m}{\mathrm{MAD}},\quad |M|\ge 3.5 \Rightarrow \text{flag}
\]

(Iglewicz & Hoaglin modified Z; constant `MAD_SCALE = 0.6745`.)

\[
\mathrm{IQR}=Q_3-Q_1,\quad
\text{flag if } x < Q_1-1.5\cdot\mathrm{IQR}\ \text{or}\ x > Q_3+1.5\cdot\mathrm{IQR}
\]

If MAD \(=0\), modified Z is unavailable. If \(s=0\), classic Z is unavailable. Status may become `unreliable_peer_dispersion`.

---

## 2. Peer-relative anomaly detection

### 2.1 Inputs

- Available current-period ratios in PKR (`PRIMARY_RATIOS` in `comparability.py`).
- Peer key: `(peer_sector, financial_year, reporting_basis, ratio_name, currency)`.
- Phase 14: `reporting_basis` for grouping may be harmonized `standalone` while `reporting_basis_original` preserves separate/unconsolidated (`phase14/basis.py`).

### 2.2 Group construction

- Eligibility filters: primary ratio set, `period_designation=current`, `currency=PKR`, parseable value, non-empty basis and peer sector.
- Default sectors historically cement + textile_composite; Phase 13+ may widen allowed sectors while still grouping by `peer_sector`.
- Minimum full group size: **4** (primary). Phase 14 extended track: **n=3** with **≥2** methods agreeing for anomaly claim.

### 2.3 Leave-one-out scoring

For subject company \(c\) in group \(G\):

1. Compute stats on \(G\setminus\{c\}\).
2. Score \(c\)'s ratio with Z / modified-Z / IQR.
3. `is_anomaly=yes` when any method flags and status is `anomaly` (subject to extended-track agreement rules).

### 2.4 Evidence attribution

`provenance_for_ratio` maps each ratio to input metrics (`RATIO_INPUT_METRICS`) and looks up current available observations by `(company, year, basis, metric)`.

**Phase 18 correction:** lookup uses `reporting_basis_original` (not harmonized `standalone`), recovering 15 Phase 17 peer findings that previously had empty `source_observation_ids`.

### 2.5 Worked example (Phase 13 artefact)

Finding `ANOM_00003_KOHC_2022_separate_asset_turnover`:

| Field | Value |
| --- | --- |
| Company | KOHC |
| Metric | asset_turnover \(=\mathrm{revenue}/\mathrm{total\_assets}\) |
| Observed | 0.75839545 |
| LOO peer median (n=4) | 0.45996039 |
| Z | 4.32429348 |
| Modified Z | 4.0466063 |
| Methods | z_score; modified_z_score; iqr |
| Source OIDs | `KOHC_FY2022_SEPARATE_PL_revenue_CUR_2022`; `KOHC_FY2022_SEPARATE_FP_total_assets_CUR_2022` |
| Peer group | `cement\|FY2022\|separate\|asset_turnover\|PKR` |

Interpretation: **statistical unusualness relative to leave-one-out cement peers**, not a fraud label.

### 2.6 Limitations

- Small \(n\) (especially LOO peers = 2–3).
- Industry heterogeneity within sector labels.
- Single-method flags weaker than multi-method.
- Extreme peers can move mean/stdev/IQR (Phase 19 drop-extreme experiment).
- Canonical Phase 14 vs experimental Phase 17 overlays must not be summed as one finding population.

---

## 3. Cross-statement inconsistency detection

Engine: `scripts/cross_statement/engine.py`  
Rules: `scripts/cross_statement/rules.py`

YoY growth helper:

\[
g(t)=\frac{v_t-v_{t-1}}{|v_{t-1}|}
\]

with explicit failure on missing or zero prior.

### R1 — Net profit vs operating cash flow

- Inputs: `profit_after_tax`, `operating_cash_flow` (+ priors).
- Medium: PAT \(g\ge 0.20\) and OCF \(g\le -0.20\) (or opposite).
- High / detected: opposite signs with \(|g|\ge 0.35\) each.
- Limitation: WC timing and non-cash items can legitimately diverge.

### R2 — Revenue vs trade receivables

- Flag when receivables growth \(\ge 0.30\) and gap vs revenue growth \(\ge 0.25\) (high if gap \(\ge 0.50\)).
- Limitation: credit policy / mix shifts.

### R3 — Inventory vs cost of sales

- Analogous growth-gap rule; uses \(\lvert\mathrm{COS}\rvert\) for ratio stability when COS stored negative.

### R4 — Borrowings vs finance costs

- Total borrowings = ST + LT (available components).
- Opposite large moves / thresholded divergences → medium or high.
- Limitation: rate changes, capitalization, FX.

### R5 — Capex vs asset base (**proxy**)

- Compares YoY growth of `capital_expenditure` vs `total_assets`.
- PPE, depreciation, disposals **unavailable** in schema; **not** a PPE roll-forward.
- Evidence completeness explicitly `partial_proxy_without_ppe_rollforward`.

### R6 — Balance-sheet identity

- Compares total assets vs total liabilities + equity.
- Residuals may be rounding or incomplete mapping.

Severities `none|medium|high` are **heuristic bands**, not calibrated risk scores.

---

## 4. Historical year-over-year anomaly detection

Implemented in `scripts/phase13/historical.py`.

1. Restrict to `participate_historical=yes` (canonical) or experimental overlay eligibility.
2. Use temporal metrics with `calculation_status=available` for `HIST_METRICS` set.
3. Pool percent changes by `(peer_sector, metric_name, reporting_basis)`.
4. Require pool size ≥ `MIN_CHANGE_POOL=6` and LOO peers ≥ 4.
5. Score with same Z / modified-Z / IQR toolkit.
6. Require \(|\%\Delta|\ge MIN_ABS_PCT=0.20\).
7. Prefer multi-method agreement (implementation requires ≥2 methods or robust modified-Z path per module docstring) before `is_anomaly=yes`.
8. Missing years are exclusions—**never imputed as zero**.

### Limitations

- Extreme percentages when base near zero.
- Cannot separate one-off events from structural change without narrative context.
- Industry pools remain modest.

---

## 5. Indicator inventory (detector use)

| Metric / ratio | Extracted or derived | Peer | Cross | Hist |
| --- | --- | --- | --- | --- |
| revenue, gross_profit, operating_profit, profit_after_tax | Extracted | via ratios | R1–R3 | yes |
| operating_cash_flow | Extracted | via OCF/PAT ratio | R1 | yes |
| trade_receivables, inventory, cost_of_sales | Extracted | via liquidity ratios | R2–R3 | yes |
| borrowings, finance_cost, equity, total_liabilities | Extracted | D/E | R4, R6 | yes |
| total_assets, capital_expenditure | Extracted | asset turnover | R5–R6 | yes |
| current_assets, current_liabilities | Extracted | CR/QR | — | yes |
| Eight primary ratios | Derived | yes | — | — |
| depreciation / PPE gross | **Not in Stage B metric list** | — | blocks full R5 | — |

Full extracted metric list (28): see Stage B `metric_name` distinct values in Dataset Documentation.

---

## 6. Explanation generation

Phase 13 explanations (`scripts/phase13/explain.py` + `evidence_explanations/`) attach observation IDs and PDF pages to unified findings. Peer templates (`peer_anomaly/explain.py`) embed values, peer median, methods, and provenance paths.

Phase 18 refreshes explanation PDF text for remediated copies when provenance is recovered.

---

## 7. What is not implemented in this methodology

- Supervised fraud classification.
- Beneish M-score / Altman Z as production detectors in the PSX research pipeline.
- Automatic merging of related multi-detector findings.
- Calibrated probabilistic risk scores.
