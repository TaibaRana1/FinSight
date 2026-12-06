# PSX Financial Extraction Summary (All collected PDFs)

- Generated (UTC): `2026-12-06T13:28:33Z`
- PDFs processed: **93**
- PDFs missing on disk (requested but absent): **0**
- Total observations (incl. comparative): **6209**
- Current-period observations: **3109**
- Comparative-period observations: **3100**

## Company coverage (current-period rows)

- ACPL: 126
- ANL: 48
- BWCL: 94
- CHCC: 113
- DGKC: 235
- FCCL: 121
- FML: 125
- GATM: 145
- ILP: 155
- KML: 126
- KOHC: 114
- KTML: 268
- LUCK: 234
- MLCF: 234
- NCL: 269
- NML: 272
- PIOC: 99
- POWER: 72
- SFL: 259

## Financial-year coverage

- FY2021: 557
- FY2022: 629
- FY2023: 637
- FY2024: 626
- FY2025: 660

## Coverage by statement type

- cash_flows: 555
- financial_position: 1089
- profit_or_loss: 1465

## Coverage by statement basis

- consolidated: 1047
- separate: 1440
- unconsolidated: 622

## Coverage by standardized item (current-period)

- finance_cost: 129
- current_liabilities: 127
- gross_profit: 127
- revenue: 126
- cash_and_cash_equivalents: 125
- distribution_cost: 125
- investing_cash_flow: 125
- profit_before_tax: 125
- inventory: 123
- other_income: 123
- total_assets: 123
- cost_of_sales: 122
- financing_cash_flow: 121
- current_assets: 120
- income_tax_expense: 118
- operating_cash_flow: 118
- profit_after_tax: 118
- administrative_expenses: 115
- other_expenses: 114
- net_change_in_cash: 113
- short_term_borrowings: 113
- trade_receivables: 110
- equity: 106
- operating_profit: 102
- long_term_borrowings: 84
- capital_expenditure: 78
- total_liabilities: 58
- profit_before_levy_and_tax: 21

## Extraction methods

- dual_column_text: 75
- text_pdf: 2847
- word_ordered_text: 187

## Confidence (current-period)

- min=0.765 median≈0.9 max=0.9

## Confidence distribution

- 0.9: 1897
- 0.85: 1137
- 0.81: 48
- 0.77: 27

## Validation status counts

- needs_review: 8
- passed_crosscheck: 733
- unvalidated: 5468

## Validation issues: 1148 (errors=0, warnings=400, info=748; missing_priority=391)

### Missing-priority item frequency

- total_liabilities: 74
- capital_expenditure: 52
- long_term_borrowings: 49
- operating_profit: 28
- equity: 26
- short_term_borrowings: 22
- trade_receivables: 22
- net_change_in_cash: 17
- current_assets: 12
- operating_cash_flow: 12
- profit_after_tax: 12
- financing_cash_flow: 9
- inventory: 9
- total_assets: 9
- cost_of_sales: 8
- cash_and_cash_equivalents: 7
- current_liabilities: 5
- investing_cash_flow: 5
- profit_before_tax: 5
- revenue: 4
- gross_profit: 3
- finance_cost: 1

## Empty extractions / manual-OCR flags

- empty_extraction log rows: 4
- needs_manual_or_ocr / failed log rows: 3

- `PIOC_FY2021_ANNUAL` extracted_statement: separate/cash_flows@p50 n=0 [empty_extraction]
- `PIOC_FY2022_ANNUAL` extracted_statement: separate/cash_flows@p125 n=0 [empty_extraction]
- `GATM_FY2021_ANNUAL` extracted_statement: separate/cash_flows@p65 n=0 [empty_extraction]
- `GATM_FY2021_ANNUAL` extracted_statement: separate/financial_position@p65 n=0 [empty_extraction]
- `ANL_FY2023_ANNUAL` no_statement_pages_found: page_finder returned no face pages [needs_manual_or_ocr]
- `ANL_FY2024_ANNUAL` no_statement_pages_found: page_finder returned no face pages [needs_manual_or_ocr]
- `ANL_FY2025_ANNUAL` no_statement_pages_found: page_finder returned no face pages [needs_manual_or_ocr]

## Example current-period observations

- `ACPL_FY2022_CONSOL_CF_operating_cash_flow_CUR_2022` label=`Net cash (used in) / generated from operating activities` value=(6,181) unit=unknown page=129 file=`data/raw/psx/cement/ACPL/annual/FY2022.pdf`
- `ACPL_FY2022_CONSOL_FP_total_assets_CUR_2022` label=`Total assets` value=47,215,916 unit=unknown page=126 file=`data/raw/psx/cement/ACPL/annual/FY2022.pdf`
- `ACPL_FY2022_CONSOL_PL_revenue_CUR_2022` label=`Revenue from contracts with customers` value=28,087,029 unit=unknown page=127 file=`data/raw/psx/cement/ACPL/annual/FY2022.pdf`
- `ACPL_FY2022_CONSOL_PL_gross_profit_CUR_2022` label=`Gross profit` value=4,481,503 unit=unknown page=127 file=`data/raw/psx/cement/ACPL/annual/FY2022.pdf`
- `ACPL_FY2022_UNCONSOL_CF_operating_cash_flow_CUR_2022` label=`Net cash generated from operating activities` value=1,035,661 unit=unknown page=81 file=`data/raw/psx/cement/ACPL/annual/FY2022.pdf`
- `ACPL_FY2022_UNCONSOL_FP_total_assets_CUR_2022` label=`Total assets` value=39,244,281 unit=unknown page=78 file=`data/raw/psx/cement/ACPL/annual/FY2022.pdf`
- `ACPL_FY2022_UNCONSOL_PL_revenue_CUR_2022` label=`Revenue from contracts with customers` value=20,479,142 unit=unknown page=79 file=`data/raw/psx/cement/ACPL/annual/FY2022.pdf`
- `ACPL_FY2022_UNCONSOL_PL_gross_profit_CUR_2022` label=`Gross profit` value=3,702,359 unit=unknown page=79 file=`data/raw/psx/cement/ACPL/annual/FY2022.pdf`
- `ACPL_FY2023_CONSOL_CF_operating_cash_flow_CUR_2023` label=`Net cash used in operating activities` value=(3,872,053) unit=unknown page=153 file=`data/raw/psx/cement/ACPL/annual/FY2023.pdf`
- `ACPL_FY2023_CONSOL_FP_total_assets_CUR_2023` label=`Total assets` value=57,400,202 unit=thousand page=150 file=`data/raw/psx/cement/ACPL/annual/FY2023.pdf`
- `ACPL_FY2023_CONSOL_PL_revenue_CUR_2023` label=`Revenue from contracts with customers` value=25,477,355 unit=unknown page=151 file=`data/raw/psx/cement/ACPL/annual/FY2023.pdf`
- `ACPL_FY2023_CONSOL_PL_gross_profit_CUR_2023` label=`Gross profit` value=5,674,045 unit=unknown page=151 file=`data/raw/psx/cement/ACPL/annual/FY2023.pdf`
- `ACPL_FY2023_UNCONSOL_CF_operating_cash_flow_CUR_2023` label=`Net cash generated from operating activities` value=4,881,075 unit=thousand page=89 file=`data/raw/psx/cement/ACPL/annual/FY2023.pdf`
- `ACPL_FY2023_UNCONSOL_FP_total_assets_CUR_2023` label=`Total assets` value=43,667,268 unit=thousand page=86 file=`data/raw/psx/cement/ACPL/annual/FY2023.pdf`
- `ACPL_FY2023_UNCONSOL_PL_revenue_CUR_2023` label=`Revenue from contracts with customers` value=25,477,355 unit=thousand page=87 file=`data/raw/psx/cement/ACPL/annual/FY2023.pdf`
- `ACPL_FY2023_UNCONSOL_PL_gross_profit_CUR_2023` label=`Gross profit` value=5,674,045 unit=thousand page=87 file=`data/raw/psx/cement/ACPL/annual/FY2023.pdf`
- `ACPL_FY2024_SEPARATE_CF_operating_cash_flow_CUR_2024` label=`Net cash (used in) / generated from operating activities` value=(1,854,594) unit=unknown page=83 file=`data/raw/psx/cement/ACPL/annual/FY2024.pdf`
- `ACPL_FY2024_SEPARATE_FP_total_assets_CUR_2024` label=`Total assets` value=53,174,029 unit=unknown page=80 file=`data/raw/psx/cement/ACPL/annual/FY2024.pdf`
- `ACPL_FY2024_SEPARATE_PL_revenue_CUR_2024` label=`Revenue from contracts with customers` value=28,536,528 unit=unknown page=81 file=`data/raw/psx/cement/ACPL/annual/FY2024.pdf`
- `ACPL_FY2024_SEPARATE_PL_gross_profit_CUR_2024` label=`Gross profit` value=5,294,013 unit=unknown page=81 file=`data/raw/psx/cement/ACPL/annual/FY2024.pdf`

## Outputs

- `extraction_summary_all.md` and sibling `*_all` / pilot CSVs under `data/processed/`

## Schema / layout notes

- Columns follow `data/metadata/extraction_schema_proposal.md`.
- Comparative columns are separate rows.
- `operating_expenses` only when labeled or as unlabeled total under an `Operating expenses` heading (not derived from admin+distribution).
- `total_liabilities` only when explicitly labeled (not inferred from equity + liabilities identity).
- Garbled embedded-font PL labels (e.g. ILP) may use `garbled_label_order_inferred` notes; original printed glyphs kept in notes.
- KOHC faces use absolute `Rupees` (unit=`absolute`, scale=1).
- FML dual-column faces use `dual_column_text`.
- Pilot archive: `data/processed/pilot/`.
