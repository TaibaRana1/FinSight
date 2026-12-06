# Expanded Dataset Coverage & Readiness Audit (Phase 12B)

- Generated (UTC): `2026-12-06T14:56:42Z`
- Primary input: `data/processed/expanded/`
- Supporting input: `data/processed/company_expansion/`
- Historical reference only: `data/processed/dataset_readiness/` (not used as final classifications)
- Outputs: `data/processed/expanded_readiness/`
- Phase 4/5/6 and Phase 12A expansion outputs: **not modified**

## Executive summary

| Metric | Value |
| --- | ---: |
| Companies audited | 34 |
| Observations | 8136 |
| Usable current absolute-PKR observations | 3305 |
| Overall Ready | 20 |
| Overall Partially Ready | 11 |
| Overall Not Ready | 3 |
| Overall Excluded | 0 |
| Peer-relative participants | 23 |
| Cross-statement participants | 31 |
| Historical participants | 25 |
| Evidence participants | 33 |
| Eligible peer cells | 20 |
| Evidence traceability (current rows) | 4073/4073 (100.0%) |
| Dataset ready for anomaly detection (gated) | yes_with_capability_gates |

Catalog membership ≠ analysis suitability. Comparative observations never establish current-period availability. Consolidated values are never treated as comparable to separate/unconsolidated values. Cross-industry peers are never forced.

## Baseline reconciliation

| Metric | Expected | Actual | Status |
| --- | ---: | ---: | --- |
| total_companies | 34 | 34 | match |
| cement_companies | 10 | 10 | match |
| textile_companies | 10 | 10 | match |
| new_companies_successfully_added | 14 | 14 | match |
| original_20_preserved | 20 | 20 | match |
| financial_observations | 8136 | 8136 | match |
| annual_pdfs_catalog_sum_local_pdf_count | 127 | 125 | explain |
| companies_with_3plus_consecutive_usable_years | 17 | 17 | match |
| duplicate_company_ids | 0 | 0 | match |
| duplicate_observation_ids | 0 | 0 | match |
| pso_status | collected_incomplete | collected_incomplete | match |
| peer_eligible_companies | 23 | 23 | match |
| eligible_peer_cells | 20 | 20 | match |

### Notes

- **PSO** remains collected-but-incomplete (in expansion inventory/catalog; not in the 14 successfully added expanded companies) due to missing recoverable P&L/revenue.
- Original 20 preserved: `ACPL, ADMM, ANL, BWCL, CHCC, DGKC, FCCL, FML, GATM, ILP, KML, KOHC, KTML, LUCK, MLCF, NCL, NML, PIOC, POWER, SFL`.
- New 14: `ATRL, EFERT, FATIMA, FFC, HCAR, HUBC, INDU, KAPCO, NATF, NRL, PRL, SEARL, SNGP, SYS`.

## Coverage across all 34 companies

See `company_coverage_matrix.csv`. Cohort column distinguishes `original_20` vs `phase12a_new`.

- Cement: 10 — `ACPL, BWCL, CHCC, DGKC, FCCL, KOHC, LUCK, MLCF, PIOC, POWER`
- Textile: 10 — `ADMM, ANL, FML, GATM, ILP, KML, KTML, NCL, NML, SFL`
- New domains: `automobile, fertilizer, food_consumer, oil_gas_marketing, pharmaceuticals, power_generation, refinery, technology`

## Industry representation

| Industry | Companies | Peer-capable | Cross-capable | Historical | Industry readiness |
| --- | ---: | ---: | ---: | ---: | --- |
| automobile | 2 | 0 | 2 | 1 | Not Ready |
| cement | 10 | 9 | 9 | 7 | Ready |
| fertilizer | 3 | 3 | 3 | 2 | Ready |
| food_consumer | 1 | 0 | 1 | 1 | Not Ready |
| oil_gas_marketing | 1 | 0 | 1 | 1 | Not Ready |
| pharmaceuticals | 1 | 0 | 1 | 1 | Not Ready |
| power_generation | 2 | 0 | 2 | 1 | Not Ready |
| refinery | 3 | 3 | 3 | 3 | Ready |
| technology | 1 | 0 | 1 | 1 | Not Ready |
| textile | 10 | 8 | 8 | 7 | Ready |

Industries with insufficient peer representation (<3 companies): `automobile, food_consumer, oil_gas_marketing, pharmaceuticals, power_generation, technology`.

## Company-year statement availability

`company_year_statement_matrix.csv` contains **230** company-year-basis rows.
Statement classes: Available / Partial / Missing / Non-applicable (industry taxonomy).

## Missing, unusable and non-applicable indicators

Lowest applicable coverage indicators:

- `total_liabilities` coverage=24.7% (available=42/170; missing=125; unusable=3; non-applicable CY=0)
- `capital_expenditure` coverage=32.9% (available=56/170; missing=97; unusable=17; non-applicable CY=0)
- `long_term_borrowings` coverage=34.7% (available=59/170; missing=98; unusable=13; non-applicable CY=0)
- `operating_profit` coverage=42.9% (available=73/170; missing=82; unusable=15; non-applicable CY=0)
- `total_equity` coverage=44.1% (available=75/170; missing=78; unusable=17; non-applicable CY=0)
- `operating_cash_flow` coverage=47.1% (available=80/170; missing=70; unusable=20; non-applicable CY=0)
- `current_assets` coverage=48.8% (available=83/170; missing=65; unusable=22; non-applicable CY=0)
- `inventory` coverage=50.0% (available=80/160; missing=57; unusable=23; non-applicable CY=10)

## Accounting-basis compatibility

Rule: never mix consolidated with separate/unconsolidated in peer or temporal cells.
Companies with both bases present: `ACPL, ATRL, DGKC, EFERT, FATIMA, FFC, GATM, HUBC, KTML, MLCF, NATF, NCL, NML, SEARL, SFL, SYS`.

## Peer eligibility

- Eligible peer cells: **20**
- Peer-eligible companies: **23** — `ACPL, ANL, ATRL, BWCL, CHCC, DGKC, EFERT, FATIMA, FCCL, FFC, FML, GATM, KML, KOHC, KTML, MLCF, NCL, NML, NRL, PIOC, POWER, PRL, SFL`
- Peer participants (Ready/Partial): **23** — `ACPL, ANL, ATRL, BWCL, CHCC, DGKC, EFERT, FATIMA, FCCL, FFC, FML, GATM, KML, KOHC, KTML, MLCF, NCL, NML, NRL, PIOC, POWER, PRL, SFL`

## Readiness by detection capability

- **Peer-relative Ready:** ANL, BWCL, FCCL, FML, GATM, KML, KOHC, KTML, NCL, NML, PIOC, POWER, SFL
- **Peer-relative Partial:** ACPL, ATRL, CHCC, DGKC, EFERT, FATIMA, FFC, MLCF, NRL, PRL
- **Peer-relative Excluded:** HCAR, HUBC, INDU, KAPCO, NATF, SEARL, SNGP, SYS
- **Peer-relative Not Ready:** ADMM, ILP, LUCK
- **Cross-statement Ready:** ANL, ATRL, BWCL, DGKC, EFERT, FATIMA, FCCL, FFC, FML, GATM, HCAR, HUBC, KAPCO, KML, KOHC, KTML, MLCF, NATF, NCL, NML, NRL, PIOC, POWER, PRL, SEARL, SFL, SYS
- **Historical Ready:** ATRL, BWCL, DGKC, FATIMA, FCCL, KAPCO, KML, KOHC, KTML, MLCF, NCL, NML, NRL, PIOC, POWER, SEARL, SFL
- **Evidence Ready:** ACPL, ANL, ATRL, BWCL, CHCC, DGKC, EFERT, FATIMA, FCCL, FFC, FML, GATM, HCAR, HUBC, ILP, INDU, KAPCO, KML, KOHC, KTML, LUCK, MLCF, NATF, NCL, NML, NRL, PIOC, POWER, PRL, SEARL, SFL, SNGP, SYS

### Overall

- **Ready (20):** ANL, ATRL, BWCL, DGKC, FATIMA, FCCL, FML, GATM, KAPCO, KML, KOHC, KTML, MLCF, NCL, NML, NRL, PIOC, POWER, SEARL, SFL
- **Partially Ready (11):** ACPL, CHCC, EFERT, FFC, HCAR, HUBC, INDU, NATF, PRL, SNGP, SYS
- **Not Ready (3):** ADMM, ILP, LUCK

## Evidence traceability

- Fully traceable current-period observations: **4073/4073** (100.0%).
- Non-traceable detail rows: **0** (see `evidence_traceability_audit.csv`).

## Companies ready for each capability (participate=yes)

- Peer-relative: `ACPL, ANL, ATRL, BWCL, CHCC, DGKC, EFERT, FATIMA, FCCL, FFC, FML, GATM, KML, KOHC, KTML, MLCF, NCL, NML, NRL, PIOC, POWER, PRL, SFL`
- Cross-statement: `ACPL, ANL, ATRL, BWCL, CHCC, DGKC, EFERT, FATIMA, FCCL, FFC, FML, GATM, HCAR, HUBC, INDU, KAPCO, KML, KOHC, KTML, MLCF, NATF, NCL, NML, NRL, PIOC, POWER, PRL, SEARL, SFL, SNGP, SYS`
- Historical: `ANL, ATRL, BWCL, DGKC, FATIMA, FCCL, FFC, FML, HCAR, KAPCO, KML, KOHC, KTML, MLCF, NATF, NCL, NML, NRL, PIOC, POWER, PRL, SEARL, SFL, SNGP, SYS`
- Evidence: `ACPL, ANL, ATRL, BWCL, CHCC, DGKC, EFERT, FATIMA, FCCL, FFC, FML, GATM, HCAR, HUBC, ILP, INDU, KAPCO, KML, KOHC, KTML, LUCK, MLCF, NATF, NCL, NML, NRL, PIOC, POWER, PRL, SEARL, SFL, SNGP, SYS`
- Industry-specific analysis: `ACPL, ANL, ATRL, BWCL, CHCC, DGKC, EFERT, FATIMA, FCCL, FFC, FML, GATM, HCAR, HUBC, INDU, KAPCO, KML, KOHC, KTML, MLCF, NATF, NCL, NML, NRL, PIOC, POWER, PRL, SEARL, SFL, SNGP, SYS`

## Companies requiring additional reports / extraction work

`ACPL, ADMM, CHCC, EFERT, FFC, HCAR, HUBC, ILP, INDU, LUCK, NATF, PRL, PSO, SNGP, SYS`

Priority: ADMM (no PDFs); ILP/LUCK (unit_unknown); PSO (P&L recovery); ACPL/CHCC sparse years; industries with <3 issuers for peer work.

## Industries needing further expansion

`automobile, food_consumer, oil_gas_marketing, pharmaceuticals, power_generation, technology` — cannot support peer-relative statistical analysis until ≥3 eligible issuers exist.

Future only (not in current 34): banking / insurance specialized indicators.

## Recommendations for next development phase

1. Implement detection engines **only** for company×capability pairs with `participate_*=yes` in `anomaly_detection_readiness.csv`.
2. Do not force peer comparisons in undersized industries.
3. Optionally recover PSO P&L pages and ANL FY2023–FY2025 extractions before claiming fuller coverage.
4. Resolve ILP/LUCK unit evidence before including them in absolute-PKR peer panels.
5. Expand undersized industries (auto, power, tech, pharma, food, oil marketing) if peer-relative breadth is a research goal.

## Validation results

- `all_34_companies`: **pass** — 34
- `cement_10`: **pass** — 10
- `textile_10`: **pass** — 10
- `new_14`: **pass** — ['ATRL', 'EFERT', 'FATIMA', 'FFC', 'HCAR', 'HUBC', 'INDU', 'KAPCO', 'NATF', 'NRL', 'PRL', 'SEARL', 'SNGP', 'SYS']
- `obs_8136`: **pass** — 8136
- `no_dup_companies`: **pass** — []
- `no_dup_observation_ids`: **pass** — n=0
- `original_20_preserved`: **pass** — []
- `cement_set`: **pass** — cement ids
- `textile_set`: **pass** — textile ids
- `peer_eligible_23`: **pass** — 23
- `eligible_cells_20`: **pass** — 20
- `coverage_matrix_34`: **pass** — 34
- `industry_count_10`: **pass** — ['automobile', 'cement', 'fertilizer', 'food_consumer', 'oil_gas_marketing', 'pharmaceuticals', 'power_generation', 'refinery', 'technology', 'textile']
- `source_integrity_unchanged`: **pass** — changed=[]

## Classification thresholds (documented)

- Peer Ready: ≥2 eligible year×basis cells spanning ≥2 years; Partial: ≥1 eligible cell; Excluded: usable data but no safe peers; Not Ready: no usable absolute-PKR data.
- Cross Ready: ≥6 testable same-year/basis pairs; Partial: ≥1; Not Ready: 0.
- Historical Ready: ≥3 consecutive usable years; Partial: 2; Not Ready: <2.
- Evidence Ready: ≥95% current rows fully traceable and ≥10 traceable rows; Partial: ≥70%; else Not Ready.
- Industry-specific Ready: ≥70% of applicable audited indicators present in ≥1 usable year; Partial: ≥50% or some usable years.
- Overall Ready: ≥3 of 4 core capabilities Ready; Partial: ≥1 Ready or ≥2 Partial (or peer Excluded with usable cross/historical).

## Output paths

All under `data/processed/expanded_readiness/`.
