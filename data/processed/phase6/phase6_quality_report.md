# FinSight Phase 6 — Canonical Dataset Quality Report

Generated (UTC): `2026-12-06T13:33:06Z`

> **Phase 11A clarification:** `companies.csv` / `peer_groups.csv` fields such as `sample_status=complete_fy2021_2025` are **legacy collection-oriented labels** and can overstate research-usable coverage (notably **ANL**). Do not treat catalog size (20) as Phase 7 participation (14). Corrected coverage authority: `data/processed/phase11/company_coverage_metadata.csv`. Phase 6 observation and ratio **values** were not modified by Phase 11A.

## Authoritative inputs

- `data/processed/financial_observations_all.csv` (Phase 5)
- `data/processed/validation_report_all.csv`
- `data/psx_collection/company_catalog.json`
- `data/metadata/reports.csv`
- `data/metadata/company_coverage_audit.csv`
- `data/metadata/reporting_basis_taxonomy.md`

## Output directory

`data/processed/phase6/`

## Row counts

| Dataset | Rows |
| --- | ---: |
| companies.csv | 20 |
| financial_observations.csv | 6209 |
| financial_ratios.csv | 1064 |
| temporal_metrics.csv | 2381 |
| peer_groups.csv | 20 |
| data_quality.csv | 27 |

## Validation summary

- Phase 6 quality errors: **0**
- Phase 6 quality warnings: **1**
- Ratios calculated successfully: **702** / 1064
- Temporal YoY calculated successfully: **1704** / 2381
- Current / comparative observations: **3109** / **3100**

## Schema notes

- Observations preserve original labels, units, values, PDF path/page, extraction and validation status.
- `analysis_value_pkr` is derived only when unit scaling is known; originals remain untouched.
- `reporting_basis` retains separate / unconsolidated / consolidated distinctions.
- Comparative and restated comparative rows are retained; current values are not replaced.
- Ratios and temporal metrics use current-period rows only and never cross reporting bases.

## Ratio formulas

- **gross_profit_margin**: `gross_profit / revenue`
- **operating_profit_margin**: `operating_profit / revenue`
- **net_profit_margin**: `profit_after_tax / revenue`
- **current_ratio**: `current_assets / current_liabilities`
- **quick_ratio**: `(current_assets - inventory) / current_liabilities`
- **debt_to_equity**: `total_interest_bearing_debt / equity  (total_interest_bearing_debt = long_term_borrowings + short_term_borrowings; falls back to total_liabilities / equity when both borrowing lines absent but total_liabilities present)`
- **asset_turnover**: `revenue / total_assets`
- **operating_cash_flow_to_net_profit**: `operating_cash_flow / profit_after_tax`

## Unresolved limitations

- ADMM has no local annual PDFs / observations.
- ACPL and POWER lack FY2021 PDFs.
- ANL FY2023–FY2025 PDFs produced no Phase 5 observations (extraction failure).
- Observations with `unit=unknown` lack `analysis_value_pkr` and are excluded from ratios/YoY.
- Quick ratio requires inventory; debt-to-equity may fall back to total_liabilities when borrowings absent.
- Peer panels must still filter by reporting_basis and year at analysis time.
- Anomaly detection is intentionally not implemented in Phase 6.

## Restrictions honored

- Phase 4 / Phase 5 / pilot outputs not overwritten.
- Next.js application not modified.
- No fabricated financial values.
- No git commit/push performed by this script.
