# PSX Financial Extraction Summary (Pilot)

- Generated (UTC): `2026-12-06T12:40:02Z`
- Pilot tickers: DGKC, NML, FML (FY2021–FY2025)
- PDFs processed: **15**
- PDFs missing on disk: **0**
- Total observations (incl. comparative columns): **1243**
- Current-period observations: **622**

## Coverage by company (current-period rows)

- DGKC: 231
- FML: 123
- NML: 268

## Coverage by reporting period

- FY2021: 121
- FY2022: 121
- FY2023: 124
- FY2024: 124
- FY2025: 132

## Coverage by statement type

- cash_flows: 105
- financial_position: 235
- profit_or_loss: 282

## Extraction methods

- dual_column_text: 75
- text_pdf: 547

## Confidence (current-period)

- min=0.765 median≈0.9 max=0.9

## Validation status counts

- passed_crosscheck: 136
- unvalidated: 1107

## Validation issues: 296 (errors=0, missing_priority=52)


## Example current-period observations

- `DGKC_FY2021_CONSOL_CF_operating_cash_flow_CUR_2021` label=`Net cash inflow/(outflow) from operating activities` value=6,746,177 unit=thousand page=180 file=`data/raw/psx/cement/DGKC/annual/FY2021.pdf`
- `DGKC_FY2021_CONSOL_FP_equity_CUR_2021` label=`Total equity` value=75,876,187 unit=thousand page=175 file=`data/raw/psx/cement/DGKC/annual/FY2021.pdf`
- `DGKC_FY2021_CONSOL_FP_total_assets_CUR_2021` label=`Total assets` value=144,101,308 unit=thousand page=176 file=`data/raw/psx/cement/DGKC/annual/FY2021.pdf`
- `DGKC_FY2021_CONSOL_PL_revenue_CUR_2021` label=`Revenue` value=49,074,877 unit=thousand page=177 file=`data/raw/psx/cement/DGKC/annual/FY2021.pdf`
- `DGKC_FY2021_CONSOL_PL_gross_profit_CUR_2021` label=`Gross profit` value=9,007,404 unit=thousand page=177 file=`data/raw/psx/cement/DGKC/annual/FY2021.pdf`
- `DGKC_FY2021_UNCONSOL_CF_operating_cash_flow_CUR_2021` label=`Net cash inflow/(outflow) from operating activities` value=6,161,190 unit=thousand page=110 file=`data/raw/psx/cement/DGKC/annual/FY2021.pdf`
- `DGKC_FY2021_UNCONSOL_FP_equity_CUR_2021` label=`Total equity` value=73,477,873 unit=thousand page=105 file=`data/raw/psx/cement/DGKC/annual/FY2021.pdf`
- `DGKC_FY2021_UNCONSOL_FP_total_assets_CUR_2021` label=`Total assets` value=137,894,697 unit=thousand page=106 file=`data/raw/psx/cement/DGKC/annual/FY2021.pdf`
- `DGKC_FY2021_UNCONSOL_PL_revenue_CUR_2021` label=`Revenue` value=45,107,690 unit=thousand page=107 file=`data/raw/psx/cement/DGKC/annual/FY2021.pdf`
- `DGKC_FY2021_UNCONSOL_PL_gross_profit_CUR_2021` label=`Gross profit` value=8,071,892 unit=thousand page=107 file=`data/raw/psx/cement/DGKC/annual/FY2021.pdf`
- `DGKC_FY2022_CONSOL_FP_equity_CUR_2022` label=`Total equity` value=72,643,712 unit=thousand page=197 file=`data/raw/psx/cement/DGKC/annual/FY2022.pdf`
- `DGKC_FY2022_CONSOL_FP_total_assets_CUR_2022` label=`Total assets` value=141,590,854 unit=thousand page=198 file=`data/raw/psx/cement/DGKC/annual/FY2022.pdf`
- `DGKC_FY2022_CONSOL_PL_revenue_CUR_2022` label=`Revenue` value=62,259,476 unit=thousand page=199 file=`data/raw/psx/cement/DGKC/annual/FY2022.pdf`
- `DGKC_FY2022_CONSOL_PL_gross_profit_CUR_2022` label=`Gross profit` value=11,325,231 unit=thousand page=199 file=`data/raw/psx/cement/DGKC/annual/FY2022.pdf`
- `DGKC_FY2022_UNCONSOL_FP_equity_CUR_2022` label=`Total equity` value=69,918,102 unit=thousand page=125 file=`data/raw/psx/cement/DGKC/annual/FY2022.pdf`

## Confidence distribution (current-period)

- 0.9: 331
- 0.85: 216
- 0.81: 48
- 0.77: 27

## Outputs

- `data/processed/financial_observations.csv`
- `data/processed/extraction_log.csv`
- `data/processed/validation_report.csv`
- `data/processed/statement_page_index.csv`

## Manual PDF spot-checks (sample)

| Ticker | Period | Item | Extracted | PDF page | Result |
| --- | --- | --- | --- | --- | --- |
| DGKC | FY2025 | revenue | 71,892,837 thousand | 155 | match |
| DGKC | FY2025 | gross_profit | 18,505,671 thousand | 155 | match |
| DGKC | FY2025 | total_assets | 145,924,235 thousand | 154 | match |
| DGKC | FY2025 | equity | 94,667,478 thousand | 153 | match |
| DGKC | FY2025 | operating_cash_flow | 10,034,132 thousand | 157 | match |
| DGKC | FY2024 | revenue | 66,038,689 thousand | 153 | match (title-less face) |
| NML | FY2025 | revenue | 178,167,146 thousand | 45 | match |
| NML | FY2025 | total_assets | 264,767,950 thousand | 44 | match |
| NML | FY2022 | revenue | 115,768,065 thousand | 55 | match (RREVENUE typo alias) |
| FML | FY2025 | revenue | 66,110,531 ('000) | 86 | match |
| FML | FY2025 | equity | 33,756,163 ('000) | 86 | match |
| FML | FY2025 | operating_cash_flow | (1,131,556) ('000) | 88 | match |

## Reliability verdict

**Conditional go for expanding to the remaining 21 PDFs**, with the same validation gates and spot-check sampling.

Why expand:
- 15/15 pilot PDFs processed; 0 OCR / manual interventions required for face pages.
- Core PL / FP / CF priority items extract reliably for DGKC, NML, and FML layouts.
- Manual sample of 12 key figures all matched the original PDF pages.
- Validation produced 0 arithmetic `error` rows on the final pilot run (0 errors / 296 total issues; remaining issues are `missing_priority_item` warnings and consolidated-vs-standalone divergence info).

Known gaps (flagged, not invented):
- `operating_expenses` is almost never a single labeled line in these issuers (admin + distribution kept separate).
- `operating_profit` absent on some DGKC faces (levy presentation).
- `total_liabilities` often unlabeled / not printed as a single line.
- Some cash-flow net lines / capex labels still vary by issuer-year.
- Comparative columns are preserved but not treated as originally published ground truth when restated.

Before/while expanding:
- Spot-check at least one PL + FP + CF figure per newly added issuer.
- Extend alias rules when a new issuer typo/label appears (as with NML `RREVENUE`).
- Prefer content-based face detection when statement titles are artwork-only.

## Schema note

Output columns follow `data/metadata/extraction_schema_proposal.md` with these pilot deltas:
- File name used: `financial_observations.csv` (implements proposed `extracted_line_items`).
- Comparative-column facts are separate rows (`comparative_period_label` set; current rows use `unavailable`).
- `operating_expenses` extracted only when explicitly labeled; component expenses mapped separately (`administrative_expenses`, `distribution_cost`).
- Extra standardized keys used when printed: `profit_before_levy_and_tax`, `income_tax_expense`, `administrative_expenses`, `distribution_cost`, `other_income`, `other_expenses`.
- Extraction methods observed: `text_pdf`, `dual_column_text` (FML side-by-side faces). No OCR in this pilot.
- Unlabeled section totals may be emitted with `notes=unlabeled_section_total` and synthetic original labels such as `Total current assets`.
