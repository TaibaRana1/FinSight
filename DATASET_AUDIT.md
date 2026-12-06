# FinSight Phase 2 — Dataset Audit and Extraction Readiness

Audit date: 2026-12-06  
Scope: PSX cement + textile annual report collection under `data/raw/psx/`  
Mode: **inspection and planning only** (no app changes, no anomaly/ML implementation)

---

## A. Actual findings (verified)

### A.1 Metadata vs disk integrity

Checked `reports.csv` local paths against files under `data/raw/psx/`:

- **36/36** successful report rows point to existing PDFs.
- File sizes match metadata `file_size_bytes` exactly.
- **0 orphan PDFs** (no on-disk PDF missing from metadata).
- Collection summary totals (**20 companies**, **36 collected**, **67 manual_download**, **0 quarterly PDFs**) match `reports.csv` status counts after rebuild.

### A.2 Coverage snapshot

| Metric | Value |
| --- | --- |
| Companies in inventory | 20 (10 cement, 10 textile) |
| Companies with ≥1 collected annual PDF | 9 |
| Companies with complete FY2021–FY2025 annual set | 5 (DGKC, FCCL, KOHC, NML, FML) |
| Companies with partial annual set | 4 (MLCF, CHCC, BWCL, ILP) |
| Companies with no local PDFs | 11 |
| Collected annual PDFs | 36 |
| Collected quarterly PDFs | 0 |
| Catalog rows still `manual_download` | 67 |

Annual completeness by year (collected): FY2021=5, FY2022=6, FY2023=8, FY2024=9, FY2025=8.

### A.3 Openability / text extractability

- All 36 PDFs open with `pypdf` and report page counts.
- Broader mid-document text sampling classifies **all 36 as searchable** at least in financial sections.
- Caveat: collection metadata marked `NML_FY2022` as `scanned_or_image_only` based on an **early-page** heuristic. Re-inspection shows **financial statement pages are text-extractable**. Treat the metadata flag as overly conservative for extraction planning.
- **BWCL FY2025** is a special case: statement **labels** extract, but many **numeric cells** on FP/PL faces are incomplete/garbled under plain text extraction (complex/vectorized tables). OCR or specialized table extraction will likely be required.

### A.4 Representative statement-page inspection

PDF page numbers below are **1-based pypdf indices** (may differ from printed folios).

#### 1) Complete cement — DGKC FY2025 (`data/raw/psx/cement/DGKC/annual/FY2025.pdf`, 332 pages)

| Statement | Printed/as-labeled title | PDF page |
| --- | --- | --- |
| Unconsolidated Statement of Financial Position | Unconsolidated Statement of Financial Position | 153 |
| Unconsolidated Statement of Profit or Loss | Unconsolidated Statement of Profit or Loss | 155 |
| Unconsolidated Statement of Cash Flows | Unconsolidated Statement of Cash Flows | 157 |
| Unconsolidated Statement of Changes in Equity | Unconsolidated Statement Of Changes In Equity | 158 |
| Consolidated Statement of Financial Position | CONSOLIDATED… FINANCIAL POSITION | 233 |
| Consolidated Statement of Profit or Loss | CONSOLIDATED… PROFIT OR LOSS | 235 |
| Consolidated Statement of Cash Flows | CONSOLIDATED STATEMENT OF CASH FLOWS | 237 |

Observed unit on primary faces: `(Rupees in thousand)`.  
Period: year ended 30 June 2025, with comparative 2024 columns.  
Notes section follows each basis after the face statements.

#### 2) Complete textile — FML FY2025 (`data/raw/psx/textile/FML/annual/FY2025.pdf`, 108 pages)

| Content | Observed label / context | PDF page |
| --- | --- | --- |
| Statement of Financial Position (face) | Assets / equity-liability schedule, `Rupees in '000` | 86 |
| Profit / equity / comprehensive content | Multi-statement layout; net profit & equity movements | 87 |
| Statement of Cash Flows | `CASH FLOWS FROM OPERATING ACTIVITIES` | 88 |
| Notes to the Financial Statements | `NOTES TO THE FINANCIAL STATEMENTS` | ~89+ |

No explicit consolidated set identified in the sampled FML FY2025 financial section.  
Appears to present company (standalone) financial statements.

#### 3) Partial coverage — MLCF FY2025 (`data/raw/psx/cement/MLCF/annual/FY2025.pdf`, 401 pages)

TOC (PDF page 2) lists unconsolidated FS around printed pages 200–206 and consolidated around 290–296.

Verified extractable faces:

| Statement | PDF page | Notes |
| --- | --- | --- |
| Unconsolidated Statement of Financial Position | 201 | Unit: Rupees in thousand |
| Unconsolidated Statement of Profit or Loss | 203 | Comparative column labeled **Restated** |
| Consolidated Statement of Financial Position | 291 | |
| Consolidated Statement of Profit or Loss | 293 | Comparative labeled **Restated** |

FY2021 annual PDF is missing from the local collection (manual_download).

#### 4) Complex / fragile extraction — BWCL FY2025 (`data/raw/psx/cement/BWCL/annual/FY2025.pdf`, 100 pages)

| Statement | PDF page | Extraction quality |
| --- | --- | --- |
| Statement of Financial Position | 33–34 | Labels present; amounts largely missing in text layer |
| Statement of Profit or Loss | 35 | Labels present; amounts largely missing |
| Statement of Changes in Equity | 37 | Partial |
| Statement of Cash Flows | 38 | Some numbers present but layout fragile |
| Notes | 39+ | Text notes more readable |

Also inspected NML FY2022/FY2025: dual separate + consolidated statement sets with clear face pages and `Rupees in thousand` units (see `company_coverage_audit.csv`).

### A.5 What was *not* fully verified

For collected issuers not in the deep sample set (FCCL, KOHC, CHCC, and detailed ILP audited faces), presence of PL/FP/CF is **unknown** at page level even though PDFs open and are broadly searchable. The coverage CSV marks these explicitly as `unknown`.

---

## B. Company coverage audit

Machine-readable detail: [`data/metadata/company_coverage_audit.csv`](data/metadata/company_coverage_audit.csv)

Summary:

- **Best extraction pilots now:** DGKC, NML, FML (complete years + verified faces).
- **Usable with caveats:** MLCF (missing FY2021; restated comparatives), BWCL (table extraction difficulty), ILP (single year; encoding artifacts).
- **Blocked pending collection:** ACPL, LUCK, PIOC, POWER, NCL, KTML, SFL, ANL, GATM, KML, ADMM.

---

## C. Extraction schema proposal

See [`data/metadata/extraction_schema_proposal.md`](data/metadata/extraction_schema_proposal.md).

Core idea: long-form line-item table preserving original label/value/unit/page while adding standardized names and scaled values in separate columns.

Priority mapped items: revenue, cost of sales, gross profit, operating profit, finance cost, profit after tax, total assets, current assets, inventory, trade receivables, current liabilities, total liabilities, equity, operating/investing/financing cash flow, capital expenditure.

---

## D. Accounting comparability issues (handling rules)

| Issue | Observed / expected in this dataset | Required pipeline handling |
| --- | --- | --- |
| Consolidated vs standalone | DGKC, MLCF, NML, ILP present both bases | Store `statement_basis` on every row; never mix bases in ratio/inconsistency checks |
| Fiscal year ends | Sampled issuers use **30 June** year-end | Record `fiscal_year_end_date`; do not assume all PSX firms share June YE without verification |
| Units (thousand/million) | Primary faces often `Rupees in thousand`; highlights/analysis often millions | Keep original unit; scale only into `normalized_value` |
| Currency | PKR / Rupees in samples | Store currency explicitly; no silent FX conversion |
| Missing vs zero | Dashes/blanks vs explicit 0 | Separate `is_missing` and `is_zero` flags |
| Restated comparatives | MLCF FY2025 PL comparative labeled **Restated** | Flag `is_restated_comparative`; prefer restated prior-year when issuer restates; retain originally published prior report separately |
| Annual vs quarterly | 0 quarterly PDFs collected | Keep frequency separate; do not splice YTD quarters into annual facts |
| Cumulative YTD cash flows | Not yet inspected in quarterly filings | When quarterly arrive, tag YTD vs quarter-only; forbid naive QoQ differencing without method metadata |
| Label synonyms | Net sales / revenue / net turnover; trade debts / receivables; stock-in-trade / inventory | Mapping dictionary with aliases; retain `original_item_label` |
| Operating profit definitions | “Profit from operations” vs “Profit before levy and income tax” | Do not force equivalence; map to distinct standardized keys when wording differs |
| Capex location | Face CF investing line and/or notes/CWIP | Prefer CF face amount when present; note-sourced capex must carry note reference |

---

## E. Assumptions and recommendations (not facts)

### E.1 Assumptions

1. Issuers without local PDFs still publish original annual reports on IR/PSX (catalog source URLs), but this audit did **not** re-download them.
2. Unsampled collected PDFs likely contain standard IAS-compliant faces, but that is **not verified** here.
3. Cross-statement inconsistency research will need multi-year panels of the **same basis** (preferably start with unconsolidated/separate, then optionally consolidated).

### E.2 Recommended next phase

**Recommendation: Option B — begin extraction on the 36 available PDFs while collection continues**, with a sequenced hybrid:

1. **Immediate extraction pilot (2–3 weeks of FYP effort)**  
   Start with DGKC + NML + FML (complete FY2021–FY2025, verified faces, searchable text). Prove schema, mapping, unit scaling, and dual-basis separation.
2. **Parallel collection completion (ongoing)**  
   Prioritize filling missing annual years for MLCF/CHCC/BWCL/ILP, then high-value manual issuers (LUCK, GATM, etc.). Do **not** block the pilot on full 20×5 completion.
3. **Defer broad quarterly collection until after annual extraction v1**  
   Quarterly adds YTD/cumulative complexity and currently has **0** local PDFs. Collect selective quarterlies later for intra-year inconsistency tests.

#### Trade-offs

| Option | Pros | Cons |
| --- | --- | --- |
| A. Finish all annual collection first | Cleaner final panel; fewer gaps | Delays schema validation; 11 issuers may stay slow/manual for weeks |
| **B. Extract now + collect in parallel (recommended)** | Unblocks FinSight research path; 5 complete issuers already enough for prototype inconsistency checks | Must track coverage gaps explicitly; results not yet cross-sector balanced |
| C. Collect quarterlies before extraction | Enables intra-year tests earlier | No quarterly assets yet; higher methodology risk before annual pipeline is proven |

#### Practical sequence

1. Freeze extraction schema (`extraction_schema_proposal.md`).  
2. Build page index for pilot tickers.  
3. Extract priority line items for unconsolidated/separate annual faces FY2021–FY2025.  
4. Add validation checks (arithmetic / identity) without scoring/anomaly modules.  
5. Expand to MLCF/CHCC and OCR path for BWCL.  
6. Continue manual annual collection; add quarterlies after annual v1 is stable.

---

## F. Deliverables produced

| File | Role |
| --- | --- |
| `DATASET_AUDIT.md` | This audit report |
| `data/metadata/company_coverage_audit.csv` | Per-company coverage & extractability audit |
| `data/metadata/extraction_schema_proposal.md` | Normalized extraction schema + item mapping |

Existing collection metadata/scripts/PDFs were preserved and not overwritten.
