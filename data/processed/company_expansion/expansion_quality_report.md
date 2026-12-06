# Phase 12A Expansion Quality Report

- Generated (UTC): `2026-12-06`
- Phase 4–6 canonical files: **unchanged** (hashes in `data/processed/expanded/phase6_integrity_hashes.json`).
- Baseline lock verified before expansion: **10 cement + 10 textile** (Phase 6 `companies.csv`).

## 1. Original 20 companies preserved

All original 20 companies remain in `data/processed/expanded/companies.csv` with `dataset_source=phase6_baseline`.

## 2. Cement / textile confirmation

| Industry | Existing | Expanded |
| --- | ---: | ---: |
| Cement | 10 | 10 |
| Textile | 10 | 10 |

No cement or textile companies were added or removed.

## 3. New companies researched

Selected for collection (15): PSO, SNGP, FFC, EFERT, FATIMA, HUBC, KAPCO, ATRL, NRL, PRL, SEARL, INDU, HCAR, SYS, NATF.

Researched / deferred (examples): OGDC, PPL (WAF/403); MCB/HBL/UBL (banking statement specialization); SSGC, GLAXO, AGP, TRG, AVN, COLG, PSMC, NPL (URL/access gaps).

## 4. New companies successfully added

**14 companies** with verified identity, industry, and usable absolute-PKR observations:

`SNGP, FFC, EFERT, FATIMA, HUBC, KAPCO, ATRL, NRL, PRL, SEARL, INDU, HCAR, SYS, NATF`

Collected but **not** counted as successfully added:

- `PSO` — openable FY2023–FY2024 PDFs extracted, but P&L/revenue pages were not recovered by the current extractor (BS/CF only). Retained in inventory with provenance; excluded from “successfully added”.

## 5. New industry domains represented

8 domains with ≥1 successfully added company:

- oil_gas_marketing
- fertilizer
- power_generation
- refinery
- pharmaceuticals
- automobile
- technology
- food_consumer

## 6. Annual reports collected and years covered

- Openable PDFs under `data/raw/company_expansion/`: **34**
- Years among collected PDFs: FY2021–FY2025 (company-dependent)
- Only PDFs that open with `%PDF` magic are marked collected

## 7. Validated new observations

- New-industry raw extraction rows (incl. comparative): **2,025**
- Unified expanded observations: **8,136** (baseline 6,209 + expansion)
- Units for many new reports inferred from original statement-page wording (evidence in observation `notes`, e.g. `(Rupees in thousand)` / `(Amounts in Rs. '000)`)

## 8. Updated industry coverage

See `industry_coverage_matrix.csv`. Strongest multi-company domains: fertilizer (3), refinery (3), power (2), automobile (2).

## 9. Updated peer-group eligibility

| Metric | Existing | Expanded |
| --- | ---: | ---: |
| Peer-eligible companies | 13 | 23 |
| Eligible peer cells | 17 | 20 |

Rules enforced: same industry, same year, same reporting basis, ≥3 companies, ≥3 common usable indicators; no cement↔textile; no bank↔manufacturing (no banks added).

## 10. Remaining missing indicators / gaps

- **PSO**: missing recoverable P&L/revenue in extraction
- **Oil & gas exploration**: OGDC/PPL not collected (bot protection)
- **Banking**: deferred (specialized indicators; not forced through manufacturing extractor)
- **ADMM**: still no annual-report PDFs
- **ILP / LUCK**: unit_unknown remains in Phase 6 (no fabricated units)
- **ANL FY2023–FY2025**: PDFs exist on disk; page-finder returned 0 observations in this pass — gap remains
- Sparse baseline metrics improved only where new original-report values exist

## 11. Companies suitable for anomaly capabilities (high level)

- **Cross-sectional peer anomalies**: refinery (ATRL/NRL/PRL), fertilizer (FFC/EFERT/FATIMA), plus expanded cement/textile baseline peers
- **Temporal / YoY**: companies with multi-year usable series (e.g. KAPCO, FATIMA, ATRL, SEARL, SYS, NATF, HCAR)
- **Banking-specific detectors (NIM/CAR/NPL)**: not enabled — no banks successfully added
- **Baseline cement/textile detectors**: unchanged and available

## 12. Validation and source integrity

- Phase 6 SHA-256 hashes unchanged after expansion
- Expansion outputs isolated under `data/raw/company_expansion/`, `data/processed/company_expansion/`, `data/processed/expanded/`
- No Phase 4/5/6 overwrite; no UI changes; no git commit/push
- Success claims require `successfully_added=yes` (not catalog-only)

## Coverage comparison

| Metric | Existing | Expanded |
| --- | ---: | ---: |
| Cement companies | 10 | 10 |
| Textile companies | 10 | 10 |
| Other industry domains | 0 | 8 |
| Total companies | 20 | 34 |
| Annual reports (PDF count) | 93 | 127 |
| Financial observations | 6,209 | 8,136 |
| Companies with 3+ consecutive years | 12 | 17 |
| Peer-eligible companies | 13 | 23 |
| Eligible peer cells | 17 | 20 |

## Outputs

- `data/raw/company_expansion/`
- `data/processed/company_expansion/new_company_catalog.csv`
- `data/processed/company_expansion/new_company_financial_observations.csv`
- `data/processed/company_expansion/new_company_validation_report.csv`
- `data/processed/company_expansion/new_company_extraction_log.csv`
- `data/processed/company_expansion/new_company_report_inventory.csv`
- `data/processed/company_expansion/industry_coverage_matrix.csv`
- `data/processed/company_expansion/industry_indicator_taxonomy.csv`
- `data/processed/company_expansion/expansion_quality_report.md`
- `data/processed/expanded/` (unified companies, observations, ratios, temporal metrics, peer groups, provenance, coverage comparison)
