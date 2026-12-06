# Phase 15 – Stage A Investigation Report (Read-Only)

**Generated:** 2026-12-06  
**Scope:** Dataset remediation investigation only. No original PDFs, Phase 4–14 artefacts, or expanded observation values were modified.  
**Authority baselines (frozen):** Phase 13 / Phase 14 / Phase 12B canonical readiness / company dataset audit.  
**Probe scripts (non-authoritative helpers):** `scripts/_phase15_stage_a_probe.py`, `_phase15_stage_a_probe2.py`, `_phase15_stage_a_probe3.py`, `_phase15_stage_a_spotcheck.py`.

---

## 1. Executive findings

| Issue | Root cause (evidence-based) | Fixable in Stage B without inventing data? |
|---|---|---|
| **ADMM** in 34-company universe with 0 PDFs / 0 observations | Phase 5 catalog retained ticker with `download_url: null`; empty `data/raw/psx/textile/ADMM/`; no alternate spelling/PDF found | **No PDF recovery in-repo.** Keep excluded from detectors; document exclusion. Do not fabricate reports. |
| **ILP** 310/310 `unit_unknown` | Statement headers use Unicode left single quotation mark `‘` (U+2018) in `(Rupees ‘000)`; `detect_unit()` and `_extra_unit_patterns()` miss U+2018; Phase 12A unit inference was **not** applied to Phase 6 baseline ILP/LUCK | **Yes**, with page-level PDF evidence → unit=`thousand`, scale=1000, after value QA |
| **LUCK** 467/467 `unit_unknown` | Same U+2018 / `(PKR in ‘000’)` header failure; plus **systematic consolidated revenue mis-extraction** (`31.1` = note number beside true turnover) | **Partially.** Units fixable for verified rows; consolidated revenue rows must stay non-usable or be corrected only after re-binding to the true printed amount |
| **PSO** catalogued + PDFs + 98 expansion observations, not in expanded 34 | Expansion gate requires recoverable **revenue** (`run_phase12a_expansion.py`: revenue ∈ metrics and ≥4 usable current rows). PSO extraction recovered BS/CF only | **Not for automatic inclusion.** Recommend **Outcome B** until P&L/revenue is recovered with evidence |
| Residual `unit_unknown` (ACPL 202, CHCC 180, FML 148, GATM 122) | Same/related unit detection gaps on a subset of pages; companies still have some usable absolute-PKR rows | Investigate in Stage B **after** ILP/LUCK; do not blanket-scale |

**Bottom line:** The largest analytic blockers (ILP, LUCK) are predominantly a **unit-parser Unicode / pattern gap**, not missing PDFs. ADMM is a **collection gap**. PSO is an **eligibility / P&L recovery** gap. Phase 13/14 results remain valid under existing gates because these firms were already blocked or outside the universe.

---

## 2. Dependency map (authoritative path)

How raw PDFs become detection inputs (verified by reading scripts and frozen outputs; names below are the paths actually used):

```text
data/psx_collection/company_catalog.json          # baseline 20 (+ADMM notes)
data/psx_collection/expansion_company_catalog.json # expansion incl. PSO
        │
        ▼
data/raw/psx/<sector>/<TICKER>/annual/FY*.pdf
data/raw/company_expansion/<industry>/<TICKER>/annual/FY*.pdf
        │
        ▼
Phase 4/5 extraction → data/processed/financial_observations_all.csv
        │  unit via scripts/psx_extraction/value_parsing.detect_unit()
        ▼
scripts/prepare_phase6_canonical_datasets.py
        → data/processed/phase6/{companies,financial_observations,...}.csv
        │
        ▼
scripts/run_phase12a_expansion.py (+ rebuild_phase12a_outputs.infer_unit_for_pdf for NEW firms)
        → data/processed/company_expansion/new_company_*.csv
        → data/processed/expanded/{companies,financial_observations,...}.csv   ★ research universe (34)
        │
        ▼
scripts/run_phase12b_capability_readiness.py
scripts/reconcile_phase12b_readiness.py
        → data/processed/phase12b_reconciliation/canonical_capability_readiness.csv  ★ gates
        │
        ▼
Phase 13 CCAI / Phase 14 peer expansion
        → data/processed/phase13/* , data/processed/phase14/*
        (consume expanded observations + canonical participate_* flags only)
```

### Authoritative artefacts for Stage B (read, do not overwrite)

| Layer | Path |
|---|---|
| Expanded companies | `data/processed/expanded/companies.csv` |
| Expanded observations | `data/processed/expanded/financial_observations.csv` |
| Canonical readiness | `data/processed/phase12b_reconciliation/canonical_capability_readiness.csv` |
| Latest audit | `data/processed/company_dataset_audit/*` |
| Phase 13/14 freeze | `data/processed/phase13/*`, `data/processed/phase14/*` |
| Unit detector | `scripts/psx_extraction/value_parsing.py` → `detect_unit` |
| Expansion unit helper | `scripts/rebuild_phase12a_outputs.py` → `_extra_unit_patterns`, `infer_unit_for_pdf` |
| Expansion add gate | `scripts/run_phase12a_expansion.py` (~lines 536–537: requires `revenue`) |

**Important:** Directory names alone are insufficient. Phase 6 baseline ILP/LUCK never received the Phase 12A `infer_unit_for_pdf` pass that rescued many expansion firms; quality reports explicitly left them `unit_unknown`.

---

## 3. Task 2 – ADMM

### Why included
- Original textile-composite Phase 5 sample member in `data/psx_collection/company_catalog.json`.
- Catalog notes: full FY2021–FY2025 annual-report PDFs could not be verified; `download_url: null`; retained without fabricating URLs or replacing the ticker.
- Propagated unchanged into Phase 6 → expanded 34 → readiness (all `Not Ready` / `participate_*=no`).

### Search results
| Search | Result |
|---|---|
| `data/raw/psx/textile/ADMM/` | Directory exists; **annual/ and quarterly empty** |
| Glob `*Artistic*`, `*Denim*`, `*ADMM*.pdf` under `data/raw` | **No PDFs** |
| Alternate tickers / renamed folders | None found |
| Extraction / observations | **0** rows in expanded observations |
| Phase 13/14 | Explicitly excluded from all detectors (validation expects this) |

### Conclusion / recommendation
- Exclusion from detectors is **correct**.
- **Stage B:** Keep ADMM in the frozen 34-company identity set (preserve universe continuity) but record an explicit `exclusion_decisions` row: `retain_universe_shell; no_pdfs; no_observations; all_detectors_blocked`.
- Do **not** download or invent reports in Phase 15 Stage B unless the user separately supplies verified PDFs.
- Do **not** remove ADMM silently from `companies.csv` (would break Phase 13/14 “34 companies” invariants); any universe change must be versioned and documented.

---

## 4. Task 3 – ILP and LUCK unit problems

### Observation facts
| Company | Obs rows | Current | `availability_status` | `unit` | Usable abs-PKR current |
|---|---:|---:|---|---|---:|
| ILP | 310 | 155 | all `unit_unknown` | all `unknown` | 0 |
| LUCK | 467 | 234 | all `unit_unknown` | all `unknown` | 0 |

Both have 5 annual PDFs on disk (FY2021–FY2025) and participate in **evidence** only (`participate_evidence_explanations=yes`).

### How statements express money (PDF-verified)

| Company | FY | Statement page (example) | Printed header (exact from PDF text) | `detect_unit` | Verified meaning |
|---|---|---:|---|---|---|
| ILP | 2021 | 96–97 | `(Rupees ‘000)` with U+2018 | `unknown` | Thousand PKR |
| ILP | 2022 | 45 | `(Rupees ‘000)` with U+2018 | `unknown` | Thousand PKR |
| LUCK | 2021 | 191–192, 237 | `(PKR in ‘000’)` with U+2018/U+2019 | `unknown` | Thousand PKR |

### Parser failure (code-level)

In `scripts/psx_extraction/value_parsing.py`, `detect_unit` matches ASCII `'` and RIGHT quote `’` (U+2019) but **not** LEFT quote `‘` (U+2018):

```text
"(Rupees '000)"   → thousand
"(Rupees ’000)"   → thousand
"(Rupees ‘000)"   → unknown   ← actual ILP headers
"(PKR in ‘000’)"  → unknown   ← actual LUCK headers
```

`_extra_unit_patterns` in `rebuild_phase12a_outputs.py` has the same U+2018 gap (and does not treat `PKR in ‘000’` when left-quoted).  
`infer_unit_for_pdf` can still vote `thousand` via other pages’ wording, but that pass was **not** applied to baseline ILP/LUCK.

### Value spot-checks (extracted number vs PDF)

| Company | FY | Basis | Metric | Extracted raw | PDF page | On page? | Notes |
|---|---|---|---|---|---:|---|---|
| ILP | 2021 | separate | revenue | 54,962,265 | 97 | Yes | Header thousand → norm **54,962,265,000 PKR** if accepted |
| ILP | 2021 | separate | total_assets | 60,694,839 | 96 | Yes | Same |
| ILP | 2022 | separate | revenue | 90,894,049 | 45 | Yes | Same |
| LUCK | 2021 | unconsolidated | revenue | 62,940,805 | 192 | Yes | Plausible under thousand |
| LUCK | 2021 | unconsolidated | total_assets | 156,368,062 | 191 | Yes | Same |
| LUCK | 2021 | consolidated | revenue | **31.1** | 237 | Yes, but wrong field | Page shows `Revenue` / `31.1` / `267,725,109` / `162,868,206` — **31.1 is a note reference**, not turnover |

**LUCK consolidated revenue** is `31.1` for FY2021–FY2024 (all current consolidated revenue rows checked). Stage B must **not** scale `31.1 × 1000` into analytic PKR.

### Unit reconciliation evidence table (investigation samples)

Full Stage B artefact will be `unit_reconciliation.csv`. Sample rows:

| Company | FY | Statement | Original extracted value | Original unit | Verified source unit | Normalized PKR (proposed) | PDF page | Verification status | Correction reason |
|---|---|---|---|---|---|---|---:|---|---|
| ILP | 2021 | P&L (separate) | 54,962,265 | unknown | thousand PKR `(Rupees ‘000)` | 54962265000 | 97 | verified_header_and_value | Unicode quote blocked detect_unit |
| ILP | 2021 | FP (separate) | 60,694,839 | unknown | thousand PKR | 60694839000 | 96 | verified_header_and_value | same |
| ILP | 2022 | P&L (separate) | 90,894,049 | unknown | thousand PKR | 90894049000 | 45 | verified_header_and_value | same |
| LUCK | 2021 | P&L (unconsol) | 62,940,805 | unknown | thousand PKR `(PKR in ‘000’)` | 62940805000 | 192 | verified_header_and_value | same |
| LUCK | 2021 | FP (unconsol) | 156,368,062 | unknown | thousand PKR | 156368062000 | 191 | verified_header_and_value | same |
| LUCK | 2021 | P&L (consol) | 31.1 | unknown | thousand PKR header, **value is note id** | *leave unknown / needs_review* | 237 | verified_misextract | note number captured; true amount 267,725,109 on same page |

Unknown / unverified rows must remain unknown.

---

## 5. Task 4 – PSO catalogue discrepancy

### Facts
- In `expansion_company_catalog.json` with FY2023–FY2024 download URLs.
- PDFs on disk: `data/raw/company_expansion/oil_gas_marketing/PSO/annual/FY2023.pdf`, `FY2024.pdf` (openable; ~360 / ~379 pages).
- `new_company_financial_observations.csv`: **98 PSO rows**, units already `thousand`, statement types **financial_position + cash_flows only**.
- Metrics present: assets, equity, liabilities, borrowings, inventory, receivables, cash, CF lines — **no `revenue` / P&L metrics**.
- `reporting_year` column empty in expansion CSV (year encoded in `extraction_id` / inventory); inventory lists 2023 and 2024.
- **Not** in `expanded/companies.csv` or expanded observations.
- Listed in `catalog_only_outside_expanded_universe.csv`.

### Why excluded
Expansion “successfully added” gate requires recoverable **revenue** plus ≥4 usable current absolute-PKR rows. Quality report: *“PSO — openable FY2023–FY2024 PDFs extracted, but P&L/revenue pages were not recovered … excluded from successfully added.”*

Probe found early “P&L-ish” candidate pages in the PDF text layer, but the production extractor did not bind revenue lines into observations. That is an extraction gap, not proof that Stage B may invent revenue.

### Detector fitness today
| Capability | Fit? |
|---|---|
| Peer-relative | No — oil_gas_marketing peer pool already thin; no revenue/margins; not in universe |
| Cross-statement | Weak — BS/CF only; many cross rules need P&L |
| Historical YoY | Weak — only 2 years; incomplete statement set |
| Evidence explanations | Possible for extracted BS/CF lines only, if onboarded later |

### Recommendation: **B – Keep PSO catalogue-only** until missing requirements are satisfied
Specifically until: (1) revenue / key P&L lines are recovered with PDF page evidence; (2) reporting years normalized into schema fields; (3) readiness recomputed in a **new** versioned dataset without silently altering Phase 13/14 freezes.  
Do **not** auto-include to grow sample size.

---

## 6. Task 5 – Historical coverage and completeness (34 companies)

Source: `company_dataset_audit/company_inventory.csv` (usable = current + available + analysis_value_pkr).

| Consec. usable years | Companies |
|---:|---|
| 0 | ADMM, ILP, LUCK |
| 1 | ACPL, CHCC, EFERT, GATM, HUBC, INDU |
| 2 | ANL, FFC, FML, HCAR, NATF, PRL, SNGP, SYS |
| 3 | ATRL, FATIMA, SEARL |
| 4 | KAPCO, NRL, POWER |
| 5 | BWCL, DGKC, FCCL, KML, KOHC, KTML, MLCF, NCL, NML, PIOC, SFL |

### Patterns (genuine gaps vs extraction failures)

| Pattern | Companies / notes | Classification |
|---|---|---|
| No PDFs → no years | ADMM | Collection gap |
| PDFs + rows but 0 usable years | ILP, LUCK | **Extraction/unit (and LUCK consol revenue) failure** — not genuine blank reporting |
| Partial unit_unknown mixed with available | ACPL, CHCC, FML, GATM | Partial extraction/unit issues; some usable years remain |
| Sparse expansion years (1–2 PDFs) | EFERT, HUBC, INDU, etc. | Genuine collection span limits |
| Non-consecutive usable years | GATM `2023;2025` (gap 2024 usable) | Needs Stage B year-level audit (basis/unit), not zero-imputation |
| Duplicate current keys (company, year, basis, metric) | Audit: **0** global duplicates | OK |
| Multiple reporting bases | Many firms | Expected; never mix consol vs standalone in detectors (Phase 14 rule) |

Missing year ≠ zero. Stage B must not invent years.

---

## 7. Task 6 – Research suitability (current, pre-remediation)

Canonical gates ∩ audit (`research_suitability.csv`):

| Capability | Canonical participate=yes | Notes |
|---|---:|---|
| Peer-relative | 23 | Phase 14 panel; ADMM/ILP/LUCK blocked; thin industries excluded |
| Cross-statement | 31 | ADMM/ILP/LUCK out |
| Historical | 25 | Needs consecutive usable years; sparse firms out |
| Evidence | 33 | Only ADMM out |

### Focus companies

| Company | Peer | Cross | Hist | Evidence | Usable years | Indicators | Quality issues | Keep decision? |
|---|---|---|---|---|---|---|---|---|
| ADMM | no | no | no | no | 0 | none | no PDFs | **Yes – remain fully excluded** |
| ILP | no | no | no | yes | 0 (blocked) | extracted but unscaled | unit_unknown ×310 | Gates correct **until** verified unit fix |
| LUCK | no | no | no | yes | 0 (blocked) | extracted but unscaled; consol revenue wrong | unit_unknown ×467; note-id revenue | Gates correct until unit + misextract remediation |
| PSO | n/a | n/a | n/a | n/a | n/a (outside 34) | BS/CF only in expansion | no P&L | Remain catalogue-only (B) |

Canonical participation ≠ deep coverage (e.g. EFERT/HUBC/INDU peer=yes or cross=yes with only 1 usable year).

---

## 8. What was wrong vs what caused it (summary answers)

1. **Wrong:** Analytic completeness overstated by row/PDF counts for ILP/LUCK; ADMM is a hollow universe member; PSO appears “present” in catalogs/raw but absent from research tables.  
2. **Causes:** Unicode left-quote unit headers; baseline skipped Phase 12A unit inference; LUCK consol revenue bound to note numbers; ADMM never collected; PSO failed revenue gate.  
3. **Fixable with evidence:** ILP/LUCK unit scaling for PDF-verified rows; optionally residual unit_unknown on ACPL/CHCC/FML/GATM; LUCK consol revenue only via re-extraction/rebind to printed totals.  
4. **Unresolved without new inputs:** ADMM PDFs; PSO P&L; sparse expansion year spans; industries with &lt;3 issuers.  
5–12. Deferred to Stage B after remediation + validation (see plan). Frozen Phase 13/14 totals must not be rewritten; compare against them instead.

---

## 9. Stage A decision register (recommended actions for Stage B)

| ID | Action | Evidence | Risk if skipped |
|---|---|---|---|
| R1 | Patch unit patterns for U+2018 and `PKR in ‘000’` **in remediation tooling** (prefer versioned remediator over silently editing Phase 4 extracts) | PDF headers + detect_unit tests | ILP/LUCK stay unusable |
| R2 | Build `corrected_observations.csv` under `phase15_dataset_remediation/` preserving originals + normalized PKR + evidence | Spot-checks above | No audit trail |
| R3 | Reject or `needs_review` LUCK consolidated revenue `31.1` (and any similar note-id captures) | Page 237 context | False peer/hist signals |
| R4 | ADMM: exclusion_decision retain shell / all detectors blocked | Empty raw + catalog null URLs | Fake completeness |
| R5 | PSO: Outcome B catalogue-only | No revenue in expansion obs | Unsafe peer/cross use |
| R6 | Do not alter Phase 13/14 outputs; recompute readiness only on Phase 15 corrected view | Freeze rules | Break reproducibility |
| R7 | Validation suite: dupes, units, scales, basis, PDF refs, company set delta, obs-count deltas, schema compat | Task 8 | Silent corruption |
| R8 | Secondary pass: ACPL/CHCC/FML/GATM unit_unknown residuals | Audit counts | Partial underuse |

---

## 10. Artefacts in this Stage A folder

| File | Purpose |
|---|---|
| `stage_a_investigation_report.md` | This report |
| `stage_a_remediation_plan.md` | Exact Stage B plan |
| `stage_a_unit_evidence_samples.csv` | Sample PDF-verified unit rows (not a full corrected dataset) |
| `stage_a_decision_register.csv` | Machine-readable decisions |

**Not created in Stage A (deferred to Stage B):** `corrected_observations.csv`, full `unit_reconciliation.csv`, eligibility recomputes, validation pass artefacts claiming “remediation complete”.
