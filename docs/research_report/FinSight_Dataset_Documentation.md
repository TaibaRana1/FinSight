# FinSight Dataset Documentation

**Research track:** Cross-Company Financial Anomaly Intelligence (PSX annual-report corpus)  
**Authoritative observation store (post-remediation):** `data/processed/phase15_dataset_remediation/stage_b/corrected_observations.csv`  
**Company inventory table:** `docs/research_report/company_inventory_authoritative.csv`  
**Counts recalculated:** 2026-12-06 from on-disk artefacts (Git checkpoint context: `eb072f6` + subsequent local Phase 19 artefacts).

---

## 1. Data sources

Annual reports were collected for Pakistan Stock Exchange (PSX) listed issuers and stored under `data/raw/` (local; large PDFs are gitignored). Collection metadata lives in:

| Artefact | Role | Count (recalculated) |
| --- | --- | ---: |
| `data/raw/**/*.pdf` | Source annual PDFs on disk | **127** |
| `data/metadata/reports.csv` | Download/catalog report rows | **103** |
| `data/metadata/companies.csv` | Early collection company sheet | **20** |
| `data/psx_collection/company_catalog.json` | Collection catalog | supporting |
| `data/processed/expanded/companies.csv` | Research universe companies | **34** |

**Important discrepancy:** `data/metadata/companies.csv` (20) is **not** the full research universe. The expanded / Stage B inventory uses **34** company IDs. Do not use the metadata sheet as the sole company count.

Reports cover fiscal years **2021–2025** (uneven coverage by issuer). Extracted faces include profit or loss, financial position, and cash flows; notes are used for page finding and, in remediation, for LUCK note-reference quarantine—not as a complete notes-line item extractor.

Reporting bases observed in Stage B observations: `separate`, `unconsolidated`, `consolidated` (never mixed inside a peer cell; Phase 14 harmonizes separate|unconsolidated → `standalone` for **grouping only**).

---

## 2. Company universe (authoritative distinctions)

| Concept | Count | Source |
| --- | ---: | --- |
| Companies with ≥1 PDF on disk under `data/raw` | **34** tickers | filesystem walk |
| Research inventory rows (Stage B) | **34** | `corrected_company_inventory.csv` |
| Companies with usable current abs-PKR observations after Stage B | **33** | Stage B manifest (`usable_companies_after`) |
| ADMM | 0 observations (excluded shell) | Stage B exclusion decisions |
| PSO | PDFs present; P&L/revenue recovery incomplete; not added as usable analytic peer via fabrication | Stage B report |
| Canonical peer participate = yes | **23** | `canonical_capability_readiness.csv` |
| Canonical cross-statement participate = yes | **31** | same |
| Canonical historical participate = yes | **25** | same |
| Canonical evidence participate = yes | **33** | same |
| Phase 16 data-supports peer (incl. ILP/LUCK) | **25** | Phase 16 summary |
| Phase 17 experimentally promoted (ILP, LUCK × peer/cross/hist) | **6** decisions / **2** companies | `company_gate_decisions.csv` |

**PDF tickers on disk include PSO; Stage B inventory includes ADMM (shell) and excludes treating PSO as a fabricated usable issuer.** These sets both total 34 but are not identical membership—see `company_inventory_authoritative.csv`.

### Industries (Stage B inventory)

Cement, textile (incl. composite peers), fertilizer, power, oil & gas / marketing, refinery, automobile, pharmaceuticals, technology, food/consumer—as recorded per company in inventory/`peer_sector` fields. **Primary peer scoring industries with n≥4 cells remain cement and textile** (Phase 14/16).

---

## 3. Dataset statistics (recalculated)

### 3.1 PDFs

| Year tag in filename | PDF count |
| --- | ---: |
| 2021 | 19 |
| 2022 | 22 |
| 2023 | 30 |
| 2024 | 34 |
| 2025 | 22 |
| **Total** | **127** |

Sector folder PDF totals (filesystem): cement 48, textile 45, refinery 9, fertilizer 6, power_generation 5, oil_gas_marketing 4, automobile 3, pharmaceuticals 3, food_consumer 2, technology 2.

### 3.2 Observations (Stage B corrected file)

| Metric | Value |
| --- | ---: |
| Total rows in `corrected_observations.csv` | **8154** |
| Distinct `company_id` | **33** with observations (+ ADMM shell in inventory) |
| Distinct standardized metrics | **28** |
| Financial years | 2021–2025 |
| `availability_status=available` | 6591 |
| `unit_unknown` | 1447 |
| `needs_review` | 98 |
| `missing` | 18 |
| `period_designation=current` | 4082 |
| `period_designation=comparative` | 4072 |
| Reporting basis separate / consolidated / unconsolidated | 3779 / 2801 / 1574 |
| Usable = current + available + analytic abs-PKR (Stage B manifest after) | **3694** |

**Pre-remediation expanded file** (frozen input): **8136** rows (`remediation_manifest.json`). Stage B adds rebind rows and corrections → **8154**.

### 3.3 Quarantines and corrections (Phase 15)

| Item | Count |
| --- | ---: |
| Source-verified corrections (unit + rebind) | **777** |
| ILP unit corrections | 310 |
| LUCK unit corrections | 449 |
| LUCK quarantine rows (all reasons) | **18** |
| LUCK revenue note refs quarantined | 4 |
| LUCK note-reference quarantines (all metrics) | 9 |
| LUCK consol rebind rows (revenue + cost_of_sales) | 18 |
| Unresolved ILP/LUCK unit unknowns after pass | 0 |

Quarantined LUCK note-reference values (including revenue `31.1`) are **excluded** from analytic usability and must not be scaled into PKR analytics.

---

## 4. Observation schema (actual fields)

Primary fields in Stage B `corrected_observations.csv` include:

| Field | Meaning |
| --- | --- |
| `observation_id` | Stable unique ID |
| `company_id` / `ticker` / `company_name` | Issuer identity |
| `sector` / `peer_sector` | Industry labels for peer keys |
| `financial_year` | Statement year |
| `metric_name` / `standardized_metric_name` | Canonical metric |
| `original_reported_label` / `original_value_text` / `original_value_numeric` | Preserved extract |
| `normalized_value_pkr` / `analysis_value_pkr` | Absolute PKR analytic value when usable |
| `availability_status` | available / unit_unknown / needs_review / missing / quarantined pathways |
| `unit` / `unit_scale_factor` / `currency` | Unit handling |
| `statement_type` | PL / FP / CF faces |
| `reporting_basis` | separate / unconsolidated / consolidated |
| `period_designation` | current / comparative |
| `source_pdf_relative_path` / `source_pdf_page_number` / `source_report_filename` | Evidence pointers |

Example (public company, from peer finding provenance—not anonymized because PSX filings are public):  
`KOHC_FY2022_SEPARATE_PL_revenue_CUR_2022` → Kohat Cement FY2022 separate revenue, page-linked in peer anomaly `ANOM_00003_KOHC_2022_separate_asset_turnover`.

---

## 5. Cleaning and normalization (implemented)

1. **PDF page finding** (`scripts/psx_extraction/page_finder.py`) — statement face heuristics; auditor/analysis pages down-ranked.  
2. **Line extraction** (`statement_extractor.py`) — dual-column pdfplumber / word-ordered fallbacks.  
3. **Label mapping** (`item_mapping.py`) — regex rules → standardized metrics.  
4. **Value parsing** (`value_parsing.py`) — parentheses negatives; thousand/million scales; Phase 15 Unicode `‘000` unit detection.  
5. **Period split** — current vs comparative columns; comparatives not used as current analytic inputs for peer ratios.  
6. **Missing data** — status flags; no silent zero imputation for missing years in historical detector.  
7. **Reporting-basis** — retained on observations; peer grouping may harmonize labels without rewriting observation basis.  
8. **Duplicates** — peer engine deduplicates company within a peer group; observation-level dedup relies on IDs/pipeline stages (see phase reports for residual DQ issues).  
9. **Quarantine** — LUCK note-id misreads never enter abs-PKR usable set.

---

## 6. Derived ratios

Implemented in `scripts/prepare_phase6_canonical_datasets.py` (`RATIO_SPECS`):

| Ratio | Formula |
| --- | --- |
| gross_profit_margin | gross_profit / revenue |
| operating_profit_margin | operating_profit / revenue |
| net_profit_margin | profit_after_tax / revenue |
| current_ratio | current_assets / current_liabilities |
| quick_ratio | (current_assets − inventory) / current_liabilities |
| debt_to_equity | (LT + ST borrowings) / equity; fallback total_liabilities/equity if borrowings absent |
| asset_turnover | revenue / total_assets |
| operating_cash_flow_to_net_profit | operating_cash_flow / profit_after_tax |

Unavailable inputs → `calculation_status=unavailable` (blank `ratio_value`).

Phase 13 derived available ratio counts (example file `phase13/derived/financial_ratios.csv`): 945 available ratio rows across the eight metrics (recalculated Counter on that file).

---

## 7. Eligibility and readiness (do not collapse counts)

| Stage | Peer | Cross | Hist | Evidence | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| Canonical freeze (12B recon / 13–14) | 23 | 31 | 25 | 33 | Frozen gates |
| After Stage B usable data | 25 data-support | 33 | 27 | 33 | Phase 16; **not** auto-promoted |
| Phase 17 experimental overlay | +ILP,+LUCK | +ILP,+LUCK | +ILP,+LUCK | (already yes) | Separate findings file |

Peer rules (Phase 12B/14): same industry; never mix consol vs standalone; separate|unconsolidated→standalone for grouping; eligible cell ≥3 issuers with ≥3 pairwise-common indicators; Ready if ≥2 eligible cells across ≥2 years.

---

## 8. What this dataset is not

- Not a labelled fraud / non-fraud corpus.  
- Not complete coverage of all PSX sectors at peer-ready density.  
- Not a substitute for IFRS note-level audit.  
- Metadata `companies.csv` (20) must not be cited as the research universe size.
