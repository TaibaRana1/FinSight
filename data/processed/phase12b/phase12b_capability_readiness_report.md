# Phase 12B — Capability Readiness (Expanded 34-Company Dataset)

- Generated (UTC): `2026-12-06T14:54:44Z`
- Source: `data/processed/expanded/` (Phase 12A unified dataset).
- Phase 4–6 canonical files: **not modified** (integrity hashes recorded).
- Purpose: gate which companies may participate in each research capability **before** detection-engine implementation/re-run.

## Executive summary

| Metric | Value |
| --- | ---: |
| Companies audited | 34 |
| Observations | 8136 |
| Usable current absolute-PKR observations | 3305 |
| Eligible peer cells (industry×year×basis) | 20 |
| Overall Ready | 17 |
| Overall Partially Ready | 14 |
| Overall Not Ready | 3 |
| Overall Excluded | 0 |

**Rules:** same industry, same year, same reporting basis; never mix consolidated with separate/unconsolidated; never compare cement↔textile or across industries; comparative rows excluded from current-period proof; non-applicable industry indicators are not treated as missing.

## Participation by research capability

| Capability | Can participate (Ready or Partially Ready) | Count |
| --- | --- | ---: |
| Peer-relative anomaly detection | `ACPL, ANL, ATRL, BWCL, CHCC, DGKC, EFERT, FATIMA, FCCL, FFC, FML, GATM, KML, KOHC, KTML, MLCF, NCL, NML, NRL, PIOC, POWER, PRL, SFL` | 23 |
| Cross-statement inconsistency | `ACPL, ANL, ATRL, BWCL, CHCC, DGKC, EFERT, FATIMA, FCCL, FFC, FML, GATM, HCAR, HUBC, INDU, KAPCO, KML, KOHC, KTML, MLCF, NATF, NCL, NML, NRL, PIOC, POWER, PRL, SEARL, SFL, SNGP, SYS` | 31 |
| Historical / temporal anomaly | `ANL, ATRL, BWCL, DGKC, FATIMA, FCCL, FFC, FML, HCAR, KAPCO, KML, KOHC, KTML, MLCF, NATF, NCL, NML, NRL, PIOC, POWER, PRL, SEARL, SFL, SNGP, SYS` | 25 |
| Evidence explanations | `ACPL, ANL, ATRL, BWCL, CHCC, DGKC, EFERT, FATIMA, FCCL, FFC, FML, GATM, HCAR, HUBC, ILP, INDU, KAPCO, KML, KOHC, KTML, LUCK, MLCF, NATF, NCL, NML, NRL, PIOC, POWER, PRL, SEARL, SFL, SNGP, SYS` | 33 |

## Readiness detail by capability

- **Peer-relative Ready (13):** ANL, BWCL, FCCL, FML, GATM, KML, KOHC, KTML, NCL, NML, PIOC, POWER, SFL
- **Peer-relative Partially Ready (10):** ACPL, ATRL, CHCC, DGKC, EFERT, FATIMA, FFC, MLCF, NRL, PRL
- **Peer-relative Excluded (8):** HCAR, HUBC, INDU, KAPCO, NATF, SEARL, SNGP, SYS
- **Peer-relative Not Ready (3):** ADMM, ILP, LUCK
- **Cross-statement Ready (26):** ANL, ATRL, BWCL, DGKC, EFERT, FATIMA, FCCL, FFC, FML, GATM, HCAR, HUBC, KAPCO, KML, KOHC, KTML, MLCF, NATF, NCL, NML, PIOC, POWER, PRL, SEARL, SFL, SYS
- **Historical Ready (17):** ATRL, BWCL, DGKC, FATIMA, FCCL, KAPCO, KML, KOHC, KTML, MLCF, NCL, NML, NRL, PIOC, POWER, SEARL, SFL
- **Evidence Ready (33):** ACPL, ANL, ATRL, BWCL, CHCC, DGKC, EFERT, FATIMA, FCCL, FFC, FML, GATM, HCAR, HUBC, ILP, INDU, KAPCO, KML, KOHC, KTML, LUCK, MLCF, NATF, NCL, NML, NRL, PIOC, POWER, PRL, SEARL, SFL, SNGP, SYS

## Overall classification

- **Ready:** ANL, ATRL, BWCL, DGKC, FATIMA, FCCL, FML, GATM, KML, KOHC, KTML, MLCF, NCL, NML, PIOC, POWER, SFL
- **Partially Ready:** ACPL, CHCC, EFERT, FFC, HCAR, HUBC, INDU, KAPCO, NATF, NRL, PRL, SEARL, SNGP, SYS
- **Not Ready:** ADMM, ILP, LUCK
- **Excluded:** —

## Industry peer-pool limitations

Industries with fewer than 3 companies (peer-relative blocked by pool size): `automobile, food_consumer, oil_gas_marketing, pharmaceuticals, power_generation, technology`.

Companies in these industries may still participate in cross-statement, historical, and evidence capabilities when data allows.

## Detection-engine gate

Do **not** claim peer-relative detections for companies with `participate_peer_relative=no`.
Do **not** force cross-industry peer groups to inflate eligibility.
Implement detection only for company×capability pairs marked ready/partial in `capability_readiness_by_company.csv`.

## Outputs

- `capability_readiness_by_company.csv`
- `capability_detail_by_company.csv`
- `company_coverage_matrix.csv`
- `peer_group_eligibility.csv`
- `peer_eligibility_by_company_year.csv`
- `indicator_coverage.csv`
- `phase12b_capability_readiness_report.md`
