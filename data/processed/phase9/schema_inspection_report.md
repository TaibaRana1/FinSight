# Phase 9 Schema Inspection Report

Generated before implementation. **No Phase 4–8 files were modified.**

## Join keys (verified)

| Field | Phase 6 | Phase 7 | Phase 8 |
| --- | --- | --- | --- |
| Company | `company_id` (ticker-style, e.g. DGKC) | same | same |
| Year | `financial_year` (string, e.g. `2022`) | same | same |
| Basis | `reporting_basis`: `separate` / `unconsolidated` / `consolidated` | same (P7: separate+consolidated only in scored set) | same (all three appear in flags) |
| Finding ID | `observation_id` / `ratio_id` | `anomaly_id` | `anomaly_id` |

Do **not** join on company name alone. Never mix reporting bases.

## Phase 6 — evidence store

`financial_observations.csv` (6,209 rows). Provenance columns used by Phase 9:

- `observation_id`, `metric_name`, `original_reported_label`
- `analysis_value_pkr`, `original_value_numeric`, `original_value_text`
- `currency`, `unit`, `availability_status`, `validation_status`
- `reporting_basis`, `financial_year`, `period_designation`
- `source_report_filename`, `source_pdf_relative_path`, `source_pdf_page_number`
- `extraction_method`, `extraction_confidence`

`financial_ratios.csv` links ratios to numerator/denominator metric names and values.

## Phase 7 — peer findings

`peer_anomaly_results.csv` (472 scored cells).

- Flag filter: `is_anomaly == yes` → **144** findings (`detection_status=anomaly`).
- Multi-method shortlist: `method_agreement_count >= 2` → **93** (review priority, still not fraud).
- Metric field: `financial_metric` (ratio names).
- Peer stats: median, mean, stdev, MAD, Q1/Q3, size, peer IDs.
- Provenance: `source_observation_ids`, `source_pdf_*`, `source_report_filenames`.
- Methods: `methods_flagged`, `z_flag`, `modified_z_flag`, `iqr_flag`.

## Phase 8 — cross-statement findings

`cross_statement_results.csv` (600 rows).

- Flag filter: `detection_status` in `{potential_inconsistency, detected_inconsistency}` → **59**.
- Rule field: `rule_id` / `rule_name`; metrics in `relevant_metric_names`.
- Provenance: `source_observation_ids`, `source_pdf_page_references` (`metric:page`), paths/filenames.
- Growth/ratios already computed in `calculated_growth_rates_and_ratios`.

## Relationship linking (concept map, not company-year alone)

| Phase 7 metric | Shared concepts | Phase 8 rules |
| --- | --- | --- |
| `operating_cash_flow_to_net_profit` | PAT, OCF, earnings–cash | **R1** → `related` |
| `debt_to_equity` | borrowings, leverage | **R4** → `related` / `potentially_related` |
| `quick_ratio` | inventory, liquidity | **R3** → `potentially_related` |
| `net/gross/operating_profit_margin`, `asset_turnover` | revenue / PAT | **R1/R2** → `potentially_related` if metric overlap |
| `current_ratio`, unrelated pairs | no shared core concept | `not_related` |
| Same company-year, **different** `reporting_basis` | incomparable | `not_related` (basis mismatch) |

## Scripts inspected (reuse patterns only; do not modify)

- `scripts/peer_anomaly/` — detection, explain templates
- `scripts/cross_statement/` — rules R1–R6, explain templates
- Phase 9 will **read** P6–P8 outputs only; no recalculation of detection scores.

## Implementation plan

1. Unify flagged P7 + P8 findings with stable `explanation_id`.
2. Retrieve Phase 6 observations by `observation_id` (fallback: company/year/basis/metric/current).
3. Score finding pairs with explicit concept overlap reasons.
4. Emit deterministic explanations + synthetic tests under `data/processed/phase9/`.
