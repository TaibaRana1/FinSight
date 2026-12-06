# FinSight Company Dataset Audit (Read-Only)

Generated (UTC): `2026-12-06T15:20:54Z`

**Scope:** Expanded research universe + raw PDF/catalog cross-check.  
**Authority for readiness:** `data/processed/phase12b_reconciliation/canonical_capability_readiness.csv`  
**Observation source:** `data/processed/expanded/financial_observations.csv`  
**Company table:** `data/processed/expanded/companies.csv`  
**Ratio source used for indicator ratios:** `data/processed/phase13/derived/financial_ratios.csv`  

This audit **does not modify** Phase 4–13 outputs. New artefacts are written only under `data/processed/company_dataset_audit/`.

---

## 1. Totals (distinguish catalogue vs extracted data)

| Layer | Count | Notes |
| --- | ---: | --- |
| Expanded research companies (`companies.csv`) | **34** | Canonical research universe |
| Canonical readiness rows | **34** | Must be 34 |
| Companies with ≥1 extracted observation | **33** | In expanded observations |
| Companies with ≥1 usable current absolute-PKR observation | **31** | `available` + current + analysis_value_pkr |
| Companies with zero observations | **1** | See inventory (ADMM) |
| JSON-catalogued tickers (baseline ∪ expansion) | **35** | Includes tickers outside expanded 34 (e.g. PSO) |
| Catalogued outside expanded universe | **1** | See `catalog_only_outside_expanded_universe.csv` |
| Annual PDF files on disk (`data/raw/psx` + `company_expansion`) | **127** | Glob `*.pdf` |
| Expanded observation rows | **8136** | Includes comparative + non-usable |

**Critical distinction:** Being listed in a JSON catalog or having PDFs on disk is **not** the same as having extracted usable financial observations.

---

## 2. Industry coverage (expanded 34)

| Industry | Companies |
| --- | ---: |
| Cement | 10 |
| Textile | 10 |
| Automobile | 2 |
| Fertilizer | 3 |
| Food & Consumer | 1 |
| Oil & Gas | 1 |
| Pharmaceutical | 1 |
| Power Generation | 2 |
| Refinery | 3 |
| Technology | 1 |

Companies by industry: see `industry_coverage.csv`.

---

## 3. Company-wise inventory

Full table: `company_inventory.csv` (one row per expanded company).

Fields include ticker, industry, PDF counts on disk, observation counts, usable years, consecutive usable years, indicator flags, ratio availability, and canonical participation gates.

### Companies with extracted observations vs catalogue-only inside the 34

- **With extracted observations:** 33 / 34  
- **Without extracted observations:** ADMM

### Catalogued outside the expanded 34

- **PSO** (oil_gas_marketing): PDFs on disk=2; catalog years=2023;2024

---

## 4. PDF / reporting-year coverage

PDF discovery walks `data/raw/psx/**/annual/*.pdf` and `data/raw/company_expansion/**/annual/*.pdf`.

Per-company PDF counts and years are in `company_inventory.csv` columns `local_pdf_count_disk` and `pdf_years_disk`.

Aggregate PDFs on disk: **127**.

---

## 5. Financial observation coverage

| Metric | Value |
| --- | ---: |
| Total observation rows | 8136 |
| Current-period rows | 4073 |
| Comparative-period rows | 4063 |
| Usable current absolute-PKR rows | 3305 |

Availability status (all observations):

| Status | Rows |
| --- | ---: |
| available | 6591 |
| unit_unknown | 1429 |
| needs_review | 98 |
| missing | 18 |

Reporting bases among usable current absolute-PKR rows:

| Basis | Rows |
| --- | ---: |
| separate | 1566 |
| consolidated | 1149 |
| unconsolidated | 590 |

---

## 6. Financial indicator availability

Per-company matrix: `indicator_availability_matrix.csv`.

Counts of expanded companies with **at least one** usable current absolute-PKR metric in each group:

| Group | Companies with ≥1 metric |
| --- | ---: |
| revenue | 30 |
| expenses | 31 |
| profit | 31 |
| assets | 31 |
| liabilities | 31 |
| equity | 25 |
| debt | 27 |
| cash_flows | 30 |

Available calculated ratios (from `financial_ratios.csv` with `calculation_status=available`):

| Ratio | Companies with ≥1 available value |
| --- | ---: |
| gross_profit_margin | 30 |
| operating_profit_margin | 23 |
| net_profit_margin | 28 |
| current_ratio | 28 |
| quick_ratio | 27 |
| debt_to_equity | 24 |
| asset_turnover | 29 |
| operating_cash_flow_to_net_profit | 26 |

---

## 7. Historical consecutive usable years

Based on usable current absolute-PKR observation years (not catalog years).

| Consecutive usable years | Companies |
| --- | ---: |
| 0 | 3 |
| 1 | 6 |
| 2 | 8 |
| 3 | 3 |
| 4 | 3 |
| ≥5 | 11 |

Canonical gate `participate_historical=yes` requires readiness Partial/Ready (typically ≥2 consecutive) — see suitability section.

---

## 8. Data quality findings

Detail: `data_quality_issues.csv`.

Observed issue classes (from actual files, not invented):

1. **ADMM** — catalogued in readiness universe with **no PDFs and no observations**.
2. **unit_unknown / needs_review / missing** availability rows (especially LUCK, ILP).
3. **Comparative vs current** nearly 50/50 split — comparatives must not be treated as independent firm-years.
4. **Multiple reporting bases** within a company (separate/consolidated/unconsolidated) — never mix in peer/cross/hist cells.
5. **Duplicate current metric keys** (same company/year/basis/metric) — counted per company in quality CSV.
6. **PSO** — PDFs exist under expansion raw tree and catalog, but **not** in expanded 34-company observation table.
7. Expansion firms often have fewer available ratios / thinner peer pools even when observations exist.

Global duplicate current-period keys (company, year, basis, metric): **0** distinct keys with count&gt;1.

---

## 9. Readiness vs actual coverage

Canonical overall counts (from readiness file):

| Overall | Count |
| --- | ---: |
| Ready | 18 |
| Partially Ready | 13 |
| Not Ready | 3 |

Participation flags:

| Gate | participate=yes |
| --- | ---: |
| Peer | 23 |
| Cross | 31 |
| Historical | 25 |
| Evidence | 33 |

Audit consecutive usable years are computed independently from observations; mismatches vs canonical `historical_consecutive_usable_years` are flagged in `data_quality_issues.csv` when present.

---

## 10. Research suitability (canonical gate ∩ actual data)

| Capability | Canonical yes | Actually usable in this audit | Companies |
| --- | ---: | ---: | --- |
| Peer-relative | 23 | 23 | ACPL, ANL, ATRL, BWCL, CHCC, DGKC, EFERT, FATIMA, FCCL, FFC, FML, GATM, KML, KOHC, KTML, MLCF, NCL, NML, NRL, PIOC, POWER, PRL, SFL |
| Cross-statement | 31 | 31 | ACPL, ANL, ATRL, BWCL, CHCC, DGKC, EFERT, FATIMA, FCCL, FFC, FML, GATM, HCAR, HUBC, INDU, KAPCO, KML, KOHC, KTML, MLCF, NATF, NCL, NML, NRL, PIOC, POWER, PRL, SEARL, SFL, SNGP, SYS |
| Historical (≥2 consec usable yrs + gate) | 25 | 25 | ANL, ATRL, BWCL, DGKC, FATIMA, FCCL, FFC, FML, HCAR, KAPCO, KML, KOHC, KTML, MLCF, NATF, NCL, NML, NRL, PIOC, POWER, PRL, SEARL, SFL, SNGP, SYS |
| Evidence (gate + extracted obs) | 33 | 33 | ACPL, ANL, ATRL, BWCL, CHCC, DGKC, EFERT, FATIMA, FCCL, FFC, FML, GATM, HCAR, HUBC, ILP, INDU, KAPCO, KML, KOHC, KTML, LUCK, MLCF, NATF, NCL, NML, NRL, PIOC, POWER, PRL, SEARL, SFL, SNGP, SYS |

**Peer caveat:** Canonical peer participation ≠ statistically meaningful peer groups. Industries with &lt;3–4 comparable firms cannot support leave-one-out peer scoring even if `participate_peer_relative=yes`.

---

## 11. Exact limitations

1. Research universe is **34** companies; JSON catalogs + raw PDFs can include extras (notably **PSO**) not in expanded observations.
2. **ADMM** is in the readiness table without data.
3. **ILP / LUCK** largely blocked analytically by `unit_unknown` despite evidence participation.
4. Cement/textile dominate usable ratio panels; multi-industry peer detection remains thin.
5. Comparative rows roughly equal current rows — easy to misuse if filters fail.
6. Consolidated vs separate bases coexist; mixing invalidates peer/cross/hist comparisons.
7. Indicator completeness is uneven (cash flow / debt lines missing for some expansion issuers).
8. Calculated ratios depend on complete inputs; many expansion firm-years remain `unavailable`.

---

## 12. Recommended improvements (do not implement in this audit)

1. Resolve `unit_unknown` for LUCK/ILP (or keep permanently excluded from analytic gates).
2. Decide PSO: either onboard into expanded observations with readiness update, or remove from active PDF/catalog demos to avoid confusion.
3. Fill missing statement lines (especially OCF, borrowings) for expansion industries where PDFs exist.
4. Deduplicate current-period observation keys where duplicates remain.
5. Publish a single “catalogue vs extracted vs usable” dashboard from these CSVs for FYP clarity.
6. For peer research claims, restrict primary results to industries with n≥4 eligible peers; treat others as cross/hist/evidence-only.

---

## Artefacts written (new directory only)

- `company_inventory.csv`
- `industry_coverage.csv`
- `indicator_availability_matrix.csv`
- `data_quality_issues.csv`
- `catalog_only_outside_expanded_universe.csv`
- `research_suitability.csv`
- `company_dataset_audit_report.md` (this file)
