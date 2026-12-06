# FinSight Phase 5 — Dataset Quality Summary

Generated (UTC): `2026-12-06T13:29:48Z`

> **Phase 11A clarification (coverage metadata):** This Phase 5 summary describes **collection/extraction** outcomes (including “complete FY2021–FY2025 local annual PDFs”). That is **not** the same as research-usable absolute-PKR observation coverage or Phase 7 peer participation. Authoritative corrected company/FY coverage for Cross-Company Financial Anomaly Intelligence is `data/processed/phase11/company_coverage_metadata.csv`. Example: ANL may have five local PDFs but only FY2021–FY2022 usable current observations in Phase 6; primary Phase 7 scores **14** companies, not 20.

## Collection

| Metric | Value |
| --- | --- |
| Companies in research sample | 20 (10 cement, 10 textile) |
| Companies with complete FY2021–FY2025 local annual PDFs | 17 |
| Companies with partial annual coverage | 2 |
| Companies with no local annual PDFs | 1 |
| Annual PDFs on disk | 93 |
| Annual rows still `manual_download` | 7 |
| Quarterly PDFs collected | 0 |

## Extraction

| Metric | Value |
| --- | --- |
| PDFs processed (`--all`) | 93 |
| Reports with ≥1 observation | 90 |
| Total observations | 6209 |
| Current-period observations | 3109 |
| Comparative-period observations | 3100 |
| Validation errors | 0 |
| Validation warnings | 400 |
| Validation info | 748 |
| Missing-priority warnings | 391 |

### Statement basis (current-period)

- `consolidated`: 1047
- `separate`: 1440
- `unconsolidated`: 622

### Restatement flags (all observations)

- `no`: 3109
- `unknown`: 2783
- `yes`: 317

### Top missing-priority warnings

- financial_position:total_liabilities not extracted: 74
- cash_flows:capital_expenditure not extracted: 52
- financial_position:long_term_borrowings not extracted: 49
- profit_or_loss:operating_profit not extracted: 28
- financial_position:equity not extracted: 26
- financial_position:trade_receivables not extracted: 22
- financial_position:short_term_borrowings not extracted: 22
- cash_flows:net_change_in_cash not extracted: 17
- financial_position:current_assets not extracted: 12
- cash_flows:operating_cash_flow not extracted: 12
- profit_or_loss:profit_after_tax not extracted: 12
- financial_position:total_assets not extracted: 9

### Warning check mix

- missing_priority_item: 391
- missing_statement: 7
- cash_flow_identity: 2

## Quality gates preserved from Phase 4

- Separate / unconsolidated / consolidated figures are stored on distinct `statement_basis` values and are never merged.
- Comparative figures are separate observation rows; originally published current-period values are not overwritten by restated comparatives.
- `is_restated_comparative` is set to `yes` only when the source face/header marks restatement; otherwise `no` / `unknown`.
- Missing values are not invented; absence surfaces as missing-priority warnings or empty extractions.
- Pilot outputs remain under `data/processed/pilot/`; Phase 4 snapshot remains under `data/processed/phase4/`.
- Next.js application was not modified.

## Spot-checks (Phase 5)

Script: `scripts/_phase5_spotcheck.py`. Selected matches against published directors’-report / face figures:

| Check | Result |
| --- | --- |
| PIOC FY2025 revenue / operating profit / PAT | Match (Rs 33,308,611 / 9,196,253 / 4,876,097 thousand) |
| KTML FY2025 separate revenue | Match (Rs 59,414,125 thousand) |
| ILP FY2023 revenue / PAT | Match (Rs 119,200,293 / 20,171,846) |
| ANL FY2021–FY2022 revenue | Match (absolute rupees) |
| GATM FY2023 unconsolidated revenue / operating profit | Match (Rs 111,967,612 / present on unconsolidated basis) |
| KML FY2025 revenue / PAT | Match |
| POWER FY2022 net revenue | Match (Rs 17,494,878 thousand) |
| MLCF FY2021 revenue | Present on unconsolidated + consolidated |
| BWCL FY2022 revenue | Net sales extracted (not gross turnover) |
| LUCK FY2024 unconsolidated revenue | Present; consolidated face needs caution (sparse numeric hit observed) |

Overall: **15/16 targeted item lookups found**; GATM required `unconsolidated` (not `separate`) basis filter.

## Empty / weak extractions

- `ANL_FY2023`–`FY2025`: no statement face pages detected (needs OCR / layout work; PDFs retained).
- Low observation counts: `BWCL_FY2021` (short/PSX packet), `GATM_FY2022` (layout fragility).
- Some cash-flow faces returned empty rows for PIOC/GATM (logged as `empty_extraction`).

## Archives

- Pilot: `data/processed/pilot/`
- Phase 4: `data/processed/phase4/`
- Phase 5 live outputs: `data/processed/*_all.*`
