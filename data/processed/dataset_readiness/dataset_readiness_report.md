# Dataset Coverage and Readiness Audit

Generated (UTC): `2026-12-06T14:14:07Z`

## Executive summary

This audit evaluates Phase 6 canonical data for Cross-Company Financial Anomaly Intelligence readiness.
It does **not** modify Phase 4–6 sources and does **not** regenerate anomaly detections.

| Metric | Value |
| --- | ---: |
| Catalog companies audited | 20 |
| Total Phase 6 observations | 6209 |
| Current-period observations | 3109 |
| Comparative-period observations | 3100 |
| Overall Ready | 15 |
| Overall Partially Ready | 2 |
| Overall Not Ready | 3 |
| Overall Excluded | 0 |
| Eligible peer-group cells (sector×year×basis) | 17 |
| Fully traceable current observations | 3109/3109 (100.0%) |
| Phase 6 source integrity unchanged | yes |

**Important:** Catalog membership ≠ analysis suitability. Comparative observations are never counted as current-period statements. Consolidated figures are never treated as comparable to separate/unconsolidated figures.

## Company coverage matrix summary

See `company_coverage_matrix.csv`.

Usable absolute-PKR company-year coverage (share of FY2021–FY2025 with ≥1 usable observation):

- **ACPL** (cement): years_usable=`2023` missing_obs_years=`2021` coverage=20.0% ratios=5 readiness=Partially Ready
- **ADMM** (textile): years_usable=`` missing_obs_years=`2021;2022;2023;2024;2025` coverage=0.0% ratios=0 readiness=Not Ready
- **ANL** (textile): years_usable=`2021;2022` missing_obs_years=`2023;2024;2025` coverage=40.0% ratios=14 readiness=Ready
- **BWCL** (cement): years_usable=`2021;2022;2023;2024;2025` missing_obs_years=`` coverage=100.0% ratios=28 readiness=Ready
- **CHCC** (cement): years_usable=`2023` missing_obs_years=`` coverage=20.0% ratios=6 readiness=Partially Ready
- **DGKC** (cement): years_usable=`2021;2022;2023;2024;2025` missing_obs_years=`` coverage=100.0% ratios=60 readiness=Ready
- **FCCL** (cement): years_usable=`2021;2022;2023;2024;2025` missing_obs_years=`` coverage=100.0% ratios=37 readiness=Ready
- **FML** (textile): years_usable=`2024;2025` missing_obs_years=`` coverage=40.0% ratios=14 readiness=Ready
- **GATM** (textile): years_usable=`2023;2025` missing_obs_years=`` coverage=40.0% ratios=26 readiness=Ready
- **ILP** (textile): years_usable=`` missing_obs_years=`` coverage=0.0% ratios=0 readiness=Not Ready
- **KML** (textile): years_usable=`2021;2022;2023;2024;2025` missing_obs_years=`` coverage=100.0% ratios=38 readiness=Ready
- **KOHC** (cement): years_usable=`2021;2022;2023;2024;2025` missing_obs_years=`` coverage=100.0% ratios=39 readiness=Ready
- **KTML** (textile): years_usable=`2021;2022;2023;2024;2025` missing_obs_years=`` coverage=100.0% ratios=80 readiness=Ready
- **LUCK** (cement): years_usable=`` missing_obs_years=`` coverage=0.0% ratios=0 readiness=Not Ready
- **MLCF** (cement): years_usable=`2021;2022;2023;2024;2025` missing_obs_years=`` coverage=100.0% ratios=72 readiness=Ready
- **NCL** (textile): years_usable=`2021;2022;2023;2024;2025` missing_obs_years=`` coverage=100.0% ratios=80 readiness=Ready
- **NML** (textile): years_usable=`2021;2022;2023;2024;2025` missing_obs_years=`` coverage=100.0% ratios=80 readiness=Ready
- **PIOC** (cement): years_usable=`2021;2022;2023;2024;2025` missing_obs_years=`` coverage=100.0% ratios=25 readiness=Ready
- **POWER** (cement): years_usable=`2022;2023;2024;2025` missing_obs_years=`2021` coverage=80.0% ratios=18 readiness=Ready
- **SFL** (textile): years_usable=`2021;2022;2023;2024;2025` missing_obs_years=`` coverage=100.0% ratios=80 readiness=Ready


## Financial-year and statement coverage

`company_year_statement_matrix.csv` contains **100** company-year rows (20×5).

Statement classes use current-period usable metrics only:
- **Available**: all priority indicators for that statement are usable.
- **Partial**: some priority indicators usable or only unusable rows present.
- **Missing**: no current-period priority indicators.

## Missing and unusable indicators

Expected company-years per indicator: **100**.

Lowest-coverage audited indicators:
- `total_liabilities` (`total_liabilities`): available=34, missing=63, unusable=3, coverage=34.0%
- `capital_expenditure` (`capital_expenditure`): available=37, missing=50, unusable=13, coverage=37.0%
- `long_term_borrowings` (`long_term_borrowings`): available=47, missing=41, unusable=12, coverage=47.0%
- `total_equity` (`equity`): available=56, missing=27, unusable=17, coverage=56.0%
- `operating_profit` (`operating_profit`): available=58, missing=28, unusable=14, coverage=58.0%


## Accounting-basis problems

Rule enforced in eligibility: **never compare consolidated vs separate/unconsolidated**.

Companies with both consolidated and standalone usable panels (not mixed in peers, but dual histories exist):
- DGKC: consol years `2021;2022;2023;2024;2025`; standalone `2021;2022;2023;2024;2025`
- MLCF: consol years `2021;2022;2023;2024;2025`; standalone `2021;2022;2023;2024;2025`
- ACPL: consol years `2022;2023`; standalone `2022;2023;2024;2025`
- LUCK: consol years `2021;2022;2023;2024;2025`; standalone `2021;2022;2023;2024;2025`
- NML: consol years `2021;2022;2023;2024;2025`; standalone `2021;2022;2023;2024;2025`
- NCL: consol years `2021;2022;2023;2024;2025`; standalone `2021;2022;2023;2024;2025`
- KTML: consol years `2021;2022;2023;2024;2025`; standalone `2021;2022;2023;2024;2025`
- ILP: consol years `2024;2025`; standalone `2021;2022;2023;2024;2025`
- SFL: consol years `2021;2022;2023;2024;2025`; standalone `2021;2022;2023;2024;2025`
- GATM: consol years `2021;2022;2023;2024;2025`; standalone `2021;2023;2024;2025`


## Peer-group eligibility

Catalog peer sectors: cement / textile_composite (`peer_groups.csv`).

Dynamic eligibility cells = `peer_sector × financial_year × reporting_basis` with:
- ≥3 usable indicators per company
- ≥3 mutually compatible companies
- same year and basis

Eligible cells: **17** / 30 evaluated.

## Readiness by capability

| Capability | Ready companies | Symbols |
| --- | ---: | --- |
| Peer-relative | 13 | FCCL, KOHC, BWCL, PIOC, POWER, NML, NCL, KTML, SFL, ANL, GATM, FML, KML |
| Peer-relative partial | 4 | DGKC, MLCF, CHCC, ACPL |
| Cross-statement | 15 | DGKC, FCCL, MLCF, KOHC, BWCL, PIOC, POWER, NML, NCL, KTML, SFL, ANL, GATM, FML, KML |
| Historical | 12 | DGKC, FCCL, MLCF, KOHC, BWCL, PIOC, POWER, NML, NCL, KTML, SFL, KML |
| Evidence explanations | 19 | DGKC, FCCL, MLCF, KOHC, CHCC, ACPL, BWCL, LUCK, PIOC, POWER, NML, NCL, KTML, ILP, SFL, ANL, GATM, FML, KML |

## Evidence traceability

Current-period rows fully traceable on required provenance fields: **3109/3109**.
Non-traceable rows are listed in `evidence_traceability_audit.csv` (failures only + summary).

Note: a stored PDF page reference is provenance metadata, not visual verification of the PDF face.

## Companies suitable for analysis

- **Overall Ready:** DGKC, FCCL, MLCF, KOHC, BWCL, PIOC, POWER, NML, NCL, KTML, SFL, ANL, GATM, FML, KML
- **Overall Partially Ready:** CHCC, ACPL
- **Overall Not Ready:** LUCK, ILP, ADMM
- **Overall Excluded:** —

## Companies requiring additional annual reports / extraction work

ACPL, ADMM, ANL, ILP, LUCK, POWER

Priority improvements:
1. Resolve **unit_unknown** blockers (notably ILP, LUCK) so absolute-PKR analysis values exist.
2. Address **standalone basis fragmentation** (separate vs unconsolidated) before expanding peer panels — do not mix with consolidated.
3. Improve sparse indicators with lowest coverage (see missing indicator table), especially `total_liabilities` and `capital_expenditure` if cross-statement scope requires them.
4. Recover ANL FY2023–FY2025 statement extractions if historical/peer depth is required for that issuer.
5. Collect ADMM annual PDFs if the 20-company catalog target must be analytically complete.

## Limitations and assumptions

- Audit uses Phase 6 `metric_name` vocabulary (`profit_after_tax` ≡ net profit; `equity` ≡ total equity).
- Statement Available/Partial/Missing thresholds are explicit countable rules documented above.
- Peer eligibility here is an audit criterion (min 3 companies, min 3 shared indicators) and may differ from Phase 7’s stored n≥4 experiment.
- No missing values were imputed; no bases were mixed; comparative rows were excluded from current-period proof.
- Phase 7/8/9 detections were not regenerated.

## Validation results

- `all_20_companies_in_coverage`: **pass** — 20
- `company_year_rows_100`: **pass** — 100
- `observation_count_reconcile`: **pass** — sum=6209 vs 6209
- `current_comparative_split`: **pass** — cur=3109 comp=3100
- `missing_plus_unusable_plus_available_eq_expected`: **pass** — per-indicator identity
- `peer_groups_never_mix_bases_in_key`: **pass** — sector|year|basis keys
- `phase6_sources_unchanged`: **pass** — sha256
- `csv_opens_company_coverage_matrix.csv`: **pass** — rows=20
- `csv_opens_company_year_statement_matrix.csv`: **pass** — rows=100
- `csv_opens_missing_indicator_analysis.csv`: **pass** — rows=18
- `csv_opens_accounting_basis_compatibility.csv`: **pass** — rows=20
- `csv_opens_peer_group_eligibility.csv`: **pass** — rows=30
- `csv_opens_peer_company_year_eligibility.csv`: **pass** — rows=300
- `csv_opens_anomaly_detection_readiness.csv`: **pass** — rows=20
- `csv_opens_evidence_traceability_audit.csv`: **pass** — rows=1
- `csv_opens_company_readiness_summary.csv`: **pass** — rows=20


## Deliverable paths

All under `data/processed/dataset_readiness/`:
- company_coverage_matrix.csv
- company_year_statement_matrix.csv
- missing_indicator_analysis.csv
- accounting_basis_compatibility.csv
- peer_group_eligibility.csv
- peer_company_year_eligibility.csv
- anomaly_detection_readiness.csv
- evidence_traceability_audit.csv
- company_readiness_summary.csv
- dataset_readiness_report.md
- validation_checks.csv
- source_integrity_check.csv
