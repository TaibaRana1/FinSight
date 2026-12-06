# Phase 7 Methodology — Peer-Relative Financial Anomaly Detection

Generated (UTC): `2026-12-06T13:37:11Z`

## Research framing

Module: **Cross-Company Financial Anomaly Intelligence**  
Parent direction: AI-Powered Trustworthy Financial Intelligence  

This phase identifies **peer-relative statistical unusualness**.  
It does **not** classify fraud, misconduct, or distress.

## Authoritative inputs (read-only)

- `data/processed/phase6/financial_ratios.csv`
- `data/processed/phase6/financial_observations.csv`
- `data/processed/phase6/temporal_metrics.csv`
- `data/processed/phase6/peer_groups.csv`
- `data/processed/phase6/ratio_formulas.md`

Phase 4 / Phase 5 / Phase 6 files are not modified.

## Peer comparability rules

A firm-year ratio enters a peer group only when all of the following match:

1. `peer_sector` (`cement` or `textile_composite`)
2. `financial_year`
3. `reporting_basis` (`separate` / `unconsolidated` / `consolidated`) — never mixed
4. `currency` = `PKR`
5. `ratio_name` (controlled vocabulary)
6. `period_designation` = `current`
7. `calculation_status` = `available` with parseable `ratio_value`

Excluded by design:

- Comparative observation rows as independent firm-years
- Unavailable / unit-unknown / imputed ratios
- Peer groups smaller than the configured minimum

### Minimum peer-group size

Primary threshold: **n ≥ 4** (full group including the focal firm).

Rationale: Phase 6 available-ratio panels yield many groups of size 4–5; n≥5 would discard too many cement/textile cells, while n=3 is unstable for MAD/IQR.

Detection scores use **leave-one-out** peers (focal firm excluded from mean/median/MAD/IQR fences).

## Statistical methods

| Method | Definition | Flag rule |
| --- | --- | --- |
| Z-score | `(x - mean) / sample_stdev` on leave-one-out peers | `|z| ≥ 2.0` |
| Modified Z-score | `0.6745 * (x - median) / MAD` | `|Mz| ≥ 3.5` (Iglewicz & Hoaglin) |
| IQR | fences `Q1 - 1.5*IQR`, `Q3 + 1.5*IQR` | outside fences |

### Zero-dispersion handling

- If MAD = 0, modified Z-score is **not** computed.
- If sample stdev = 0, classic Z-score is **not** computed.
- If dispersion is zero and IQR fences are non-informative, status = `unreliable_peer_dispersion` and no anomaly claim is made solely from collapsed dispersion.

## Metrics evaluated

Profitability: gross / operating / net profit margins  
Liquidity: current ratio, quick ratio  
Leverage: debt-to-equity  
Efficiency: asset turnover  
Cash flow: operating cash flow to net profit  

Missing ratios are excluded, never replaced with zero.

## Historical context

`temporal_metrics.csv` YoY percent changes for ratio **input metrics** are attached as supplementary context columns.  
They are **not** used as the peer-anomaly decision in Phase 7.

## Explainability

Each scored row includes a deterministic textual explanation covering metric, value, peer median, deviation, direction, methods, peer tickers, and PDF path/page provenance. No LLM text generation is used.

## Synthetic tests

Controlled numeric peer panels with known outliers are scored separately (`synthetic_test_results.csv`).  
Synthetic outcomes are never mixed into `peer_anomaly_results.csv`.

## Outputs

Directory: `data/processed/phase7/`

Reusable code: `scripts/peer_anomaly/` and `scripts/run_phase7_peer_anomaly.py`
