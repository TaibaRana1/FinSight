# 3. Financial Metric Availability Matrix

**Sources:** Stage B corrected observations; `_phase1_recalc.json` → `metric_counts`, `metric_eligibility`, `aliases`, `schema_absent_vs_request`.

## Requested item ↔ Stage B canonical name

| Requested metric | Canonical `standardized_metric_name` | CUR usable rows | Tracks with ≥2 / ≥3 / ≥5 consecutive years | Status |
|---|---|---:|---:|---|
| Revenue | `revenue` | 346 | 35 / 26 / 16 | Available |
| Cost of sales | `cost_of_sales` | 328 | 31 / 25 / 14 | Available |
| Gross profit | `gross_profit` | 348 | 36 / 26 / 16 | Available |
| Administrative expenses | `administrative_expenses` | 288 | 29 / 22 / 15 | Available |
| Selling and distribution | `distribution_cost` | 304 | 29 / 24 / 16 | **Alias** — no separate `selling_expenses` |
| Finance costs | `finance_cost` | 344 | 34 / 24 / 16 | Available |
| Operating profit | `operating_profit` | 248 | 25 / 18 / 10 | Available (thinner) |
| Profit before tax | `profit_before_tax` | 322 | 32 / 21 / 16 | Available |
| Net profit | `profit_after_tax` | 312 | 33 / 20 / 14 | **Alias** |
| Trade receivables | `trade_receivables` | 303 | 31 / 21 / 13 | Available |
| Inventory | `inventory` | 330 | 32 / 22 / 15 | Available |
| Trade payables | — | 0 | — | **MISSING from schema** |
| Cash and cash equivalents | `cash_and_cash_equivalents` | 342 | 35 / 23 / 15 | Available |
| Current assets | `current_assets` | 318 | 31 / 20 / 15 | Available |
| Current liabilities | `current_liabilities` | 326 | 32 / 22 / 15 | Available |
| Total assets | `total_assets` | 338 | 34 / 23 / 15 | Available |
| Short-term borrowings | `short_term_borrowings` | 276 | 26 / 16 / 12 | Available |
| Long-term debt | `long_term_borrowings` | 210 | 20 / 17 / 10 | **Alias** (thinner) |
| Total equity | `equity` | 266 | 29 / 20 / 13 | **Alias** |
| Operating cash flow | `operating_cash_flow` | 302 | 30 / 23 / 12 | Available |
| Investing cash flow | `investing_cash_flow` | 322 | 32 / 22 / 13 | Available |
| Financing cash flow | `financing_cash_flow` | 316 | 33 / 20 / 11 | Available |

“Tracks” = distinct `(company_id, reporting_basis)` series with usable current-period `analysis_value_pkr`.

## Observation fields (per row)

Present on Stage B CSV / observation API objects:

| Field | Maps to request |
|---|---|
| `company_id` | Company / ticker |
| `financial_year` | Financial year |
| `period_designation` / period role | Financial period (CUR vs CMP) |
| `metric_name` | Source label |
| `standardized_metric_name` | Canonical metric name |
| `analysis_value_pkr` | Value (normalized) |
| `unit`, `currency` | Unit / currency |
| `reporting_basis` | Reporting basis |
| `source_pdf_relative_path`, `source_report_filename` | Source document |
| `source_pdf_page_number` | Source page |
| `evidence_ref_id`, `observation_id` | Evidence ID |
| `availability_status`, `is_missing`, `quarantine_flag` | Extraction / usability status |
| Remediation / verification fields where present | Verification status |

## Issues identified

| Issue | Detail | Engine rule |
|---|---|---|
| Missing | `trade_payables`, `selling_expenses` | Exclude; never invent |
| Alias / naming | net profit → `profit_after_tax`; LTD → `long_term_borrowings`; equity → `equity` | Explicit alias table in engine config |
| Duplicated keys | 9 CUR key collisions in prior audit | Prefer non-quarantined / remediating observation_id |
| Unsuitable for bridging | CMP rows, null `analysis_value_pkr`, quarantined | Exclude from arithmetic |
| Thin coverage | `operating_profit`, `long_term_borrowings` | Metric-level eligibility |

## Cell-level matrices

- Prior eligible-track matrix: `_audit_data.json` → `metric_availability_matrix_eligible3`  
- Recalculated track eligibility: `_phase1_recalc.json` → `metric_eligibility`
