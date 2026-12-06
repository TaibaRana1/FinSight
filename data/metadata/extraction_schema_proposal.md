# Extraction Schema Proposal — FinSight PSX Reports

Status: **pilot-implemented** (see `data/processed/` from `scripts/extract_psx_financials.py`).  
Purpose: support later cross-statement inconsistency research while preserving original report fidelity.

Pilot deltas vs this proposal are documented in `data/processed/extraction_summary.md` (Schema note).

## 1. Design principles

1. Store **original** labels, values, units, currency, basis, and PDF provenance unchanged.
2. Add **normalized** fields beside originals; never overwrite originals.
3. Treat `missing` and `zero` as distinct.
4. Keep annual and quarterly rows in separate frequency partitions.
5. Keep consolidated and standalone/unconsolidated/separate rows as distinct bases.
6. Prefer explicit `unknown` / `unavailable` over inference.

## 2. Proposed tables

### 2.1 `extracted_line_items` (primary fact table)

One row = one reported financial item from one statement for one reporting period and basis.

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| extraction_id | string | yes | Stable unique ID, e.g. `DGKC_FY2025_ANNUAL_UNCONSOL_PL_revenue_net` |
| report_id | string | yes | Join to `reports.csv` |
| company_name | string | yes | |
| ticker | string | yes | |
| sector | string | yes | `cement` / `textile` |
| reporting_year | int | yes | Fiscal year-end calendar year |
| reporting_period | string | yes | e.g. `FY2025`, `FY2025_Q1` |
| report_frequency | string | yes | `annual` / `quarterly` |
| fiscal_year_end_date | string | no | ISO date if known, else `unknown` |
| statement_basis | string | yes | `unconsolidated` / `separate` / `consolidated` / `unknown` |
| statement_type | string | yes | see §3 |
| original_item_label | string | yes | Exact label as printed/extracted |
| standardized_item_name | string | yes | Controlled vocabulary; `unmapped` if no mapping |
| original_value_text | string | yes | Raw text including parentheses/commas |
| original_value_numeric | number/null | no | Parsed number **before** unit scaling; null if unparseable |
| normalized_value | number/null | no | Value scaled to absolute currency units (e.g. PKR); null if unit unknown |
| value_sign_convention | string | yes | `as_reported` / `parentheses_negative` / `unknown` |
| currency | string | yes | Usually `PKR`; else as stated / `unknown` |
| unit | string | yes | `absolute` / `thousand` / `million` / `billion` / `unknown` |
| unit_scale_factor | number/null | no | e.g. 1000 for thousand; null if unknown |
| comparative_period_label | string | no | e.g. `2024`, `2024 restated` |
| is_restated_comparative | string | yes | `yes` / `no` / `unknown` |
| is_missing | string | yes | `yes` if blank/dash-as-missing; `no` if numeric zero or value present |
| is_zero | string | yes | `yes` only when explicitly reported as 0 |
| source_pdf_filename | string | yes | Basename only |
| source_pdf_relative_path | string | yes | Repo-relative path |
| source_pdf_page_number | int | yes | 1-based PDF page index (not printed folio unless identical) |
| printed_page_label | string | no | Printed page number/label if different |
| extraction_method | string | yes | `text_pdf` / `table_parser` / `ocr` / `manual` / `unknown` |
| extraction_confidence | number | yes | 0.0–1.0 |
| validation_status | string | yes | `unvalidated` / `passed_crosscheck` / `failed_crosscheck` / `needs_review` |
| notes | string | no | Free text; no silent transforms |

### 2.2 `statement_page_index` (page map)

| Field | Notes |
| --- | --- |
| report_id | |
| statement_basis | |
| statement_type | |
| pdf_page_start | Inclusive |
| pdf_page_end | Inclusive if known |
| title_as_printed | Exact heading |
| unit_as_printed | e.g. `(Rupees in thousand)` |
| currency_as_printed | |
| mapping_status | `verified` / `candidate` / `unknown` |

### 2.3 `item_mapping_dictionary` (controlled vocabulary)

| Field | Notes |
| --- | --- |
| standardized_item_name | Canonical key |
| statement_type | Where expected |
| alias_patterns | Regex/literal aliases |
| sector_notes | Cement/textile naming quirks |
| mapping_confidence_default | |

## 3. Statement types

Controlled values for `statement_type`:

- `profit_or_loss`
- `financial_position`
- `cash_flows`
- `changes_in_equity`
- `notes`
- `other` (highlights / horizontal analysis — mark explicitly; do not mix with audited face statements without flag)

## 4. Priority standardized item mapping

### 4.1 Profit or loss

| standardized_item_name | Common original labels observed / expected |
| --- | --- |
| revenue | Revenue from contracts with customers - net; Revenue; Net sales; Net turnover; Gross turnover less rebates/tax (derive carefully) |
| cost_of_sales | Cost of sales |
| gross_profit | Gross profit |
| operating_profit | Profit from operations; Operating profit; Profit before levy and income tax (**not equivalent — map separately if needed**) |
| finance_cost | Finance cost; Finance costs; Interest expense |
| profit_after_tax | Profit for the year; Profit after taxation; Net profit for the year |

Additional recommended keys (supporting, not required for v1):  
`distribution_cost`, `administrative_expenses`, `other_income`, `other_expenses`, `profit_before_tax`, `income_tax_expense`, `levy_final_taxes`.

### 4.2 Financial position

| standardized_item_name | Common original labels |
| --- | --- |
| total_assets | Total assets |
| current_assets | Total current assets / Current assets |
| inventory | Stock in trade; Stock-in-trade; Inventories |
| trade_receivables | Trade debts; Trade receivables |
| current_liabilities | Total current liabilities / Current liabilities |
| total_liabilities | Total liabilities (may require sum of non-current + current if not printed) |
| equity | Total equity; Share capital and reserves total |

### 4.3 Cash flows

| standardized_item_name | Common original labels |
| --- | --- |
| operating_cash_flow | Net cash from / (used in) operating activities |
| investing_cash_flow | Net cash from / (used in) investing activities |
| financing_cash_flow | Net cash from / (used in) financing activities |
| capital_expenditure | Payments for property, plant and equipment; Capital expenditure on PPE; Capex (often within investing section or notes/CWIP) |

## 5. Normalization rules (non-destructive)

1. Parse `original_value_text` → `original_value_numeric` without applying unit scale.
2. If unit is known: `normalized_value = original_value_numeric * unit_scale_factor`.
3. If unit unknown: leave `normalized_value` null; do not invent scale.
4. Parentheses or trailing `-` negatives recorded via `value_sign_convention`.
5. Dash / blank / `—` → `is_missing=yes`, not zero.
6. Explicit `0` / `0.00` → `is_zero=yes`, `is_missing=no`.
7. Restated comparative columns stored as separate rows or as comparative fields with `is_restated_comparative=yes`.
8. Never replace an original annual value with a quarterly YTD figure.

## 6. Suggested file outputs (future implementation)

```text
data/processed/psx/
  extracted_line_items.csv
  statement_page_index.csv
  item_mapping_dictionary.csv
  extraction_run_log.json
```

Raw PDFs remain untouched under `data/raw/psx/`.

## 7. Validation hooks (future)

Without implementing scoring now, extraction should later support:

- Arithmetic checks (e.g. gross profit ≈ revenue − cost of sales) when all inputs present.
- Balance-sheet identity checks when totals available.
- Cash-flow section totals vs net change in cash when presented.
- Cross-year continuity checks using restated vs originally published comparatives (flag mismatches; do not auto-correct).

## 8. Out of scope for this proposal

- Anomaly detection / fraud scoring
- LLM explanation generation
- Application or database schema changes in Enterprise/Next.js
