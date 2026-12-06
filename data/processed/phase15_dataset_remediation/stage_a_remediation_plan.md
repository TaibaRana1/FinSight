# Phase 15 – Stage B Remediation Plan (Do Not Execute Until Approved)

This plan is derived only from Stage A evidence. It does **not** authorize overwriting Phase 4–14 or inventing values.

---

## 1. Output location

All Stage B writes go exclusively under:

`data/processed/phase15_dataset_remediation/`

Suggested version tag in `remediation_manifest.json`: `phase15_remediation_v1`.

### Planned artefacts

| Artefact | Purpose |
|---|---|
| `remediation_report.md` | Final before/after + unresolved register |
| `corrected_company_inventory.csv` | Per-company status after remediation |
| `corrected_observations.csv` | Copy of eligible corrected rows with original + normalized fields |
| `unit_reconciliation.csv` | Full evidence table (Task 3 schema) |
| `company_year_coverage.csv` | Usable year spans before/after |
| `indicator_availability.csv` | Post-fix indicator matrix |
| `company_eligibility.csv` | Capability eligibility on corrected view |
| `data_quality_issues.csv` | Remaining issues |
| `source_evidence.csv` | PDF path/page/header quotes per correction |
| `exclusion_decisions.csv` | ADMM / PSO / misextract holds |
| `validation_checks.csv` | Automated check results |
| `remediation_manifest.json` | Hashes, counts, provenance |

Frozen inputs are referenced by path + checksum; never replaced.

---

## 2. Correction policy

1. Preserve every original field (`original_value_*`, `unit`, paths, pages).
2. Add explicit remediation columns, e.g. `remediation_unit`, `remediation_unit_scale`, `remediation_analysis_value_pkr`, `remediation_status`, `remediation_reason`, `evidence_ref_id`.
3. Set `remediation_analysis_value_pkr` **only** when:
   - PDF statement page header verifies thousand/million/absolute, **and**
   - Extracted numeric value appears on that page (or adjacent statement page), **and**
   - Value is not a note reference / share count / EPS-only line.
4. If evidence is insufficient → `remediation_status=unresolved_unit_unknown` (leave analytic value empty).
5. Never mix consolidated and standalone when deriving eligibility.
6. Do not add companies to peer groups to inflate *n*.
7. Do not change Phase 13 finding counts in place; optional **shadow** eligibility compare only.

---

## 3. Work packages

### WP-A — Unit pattern remediation tooling
- Extend remediation-local unit matcher to accept U+2018/`PKR in ‘000’` (and existing thousand/million patterns).
- Unit tests on literal header strings from ILP/LUCK PDFs.
- Prefer applying corrections in Phase 15 outputs; avoid mutating `financial_observations_all.csv` / Phase 6 files.

### WP-B — ILP full pass
- For each ILP observation with page + PDF:
  - Read header on statement page / ±2 pages.
  - If thousand verified and value on page → scale ×1000, status `corrected_unit_thousand`.
- Expected ceiling: up to 310 rows candidates; only verified rows count as corrected.
- Recompute usable years (likely FY2021–FY2025 if pages verify across reports).

### WP-C — LUCK full pass with misextract filter
- Same unit pass as ILP for unconsolidated and non-suspect rows.
- **Hard rule:** current consolidated `revenue` with value `31.1` → `needs_review_misextract_note_reference`; do **not** normalize to PKR.
- Optional Stage B stretch (only if explicitly approved): re-bind consol revenue to the large printed turnover on the same page (e.g. FY2021 p237 `267,725,109`) with separate evidence rows — this is a **value rebind**, not a unit-only fix, and must be logged distinctly.
- Until rebind is verified year-by-year, LUCK may gain unconsolidated usability while consolidated revenue-dependent ratios stay blocked.

### WP-D — ADMM exclusion packaging
- No observation inventing.
- `exclusion_decisions.csv`: retain in 34-company identity set; all detectors blocked; reason `no_local_annual_pdfs`.
- Inventory marks `research_shell=yes`.

### WP-E — PSO (Outcome B)
- Do not merge into corrected research universe.
- Document catalogue-only status + missing revenue requirement.
- Optional appendix: list expansion observation IDs available for future P&L recovery work (outside Phase 15 completion criteria unless P&L recovered).

### WP-F — Residual unit_unknown (ACPL, CHCC, FML, GATM)
- Secondary priority after ILP/LUCK.
- Same evidence rules; partial corrections only.
- Do not force historical completeness.

### WP-G — Coverage & eligibility recompute (corrected view only)
- Rebuild coverage / indicator / eligibility tables from corrected observations + frozen company list.
- Compare to Phase 12B canonical flags; explain every delta.
- Estimate detector qualification counts **on Phase 15 view** without claiming Phase 13/14 reruns unless separately commissioned.

### WP-H — Validation (Task 8)
Automated checks against original expanded dataset **and** corrected Phase 15 dataset:

- Duplicate observation keys  
- Missing company identifiers  
- Invalid financial years  
- Invalid monetary units / impossible scales  
- Incorrect normalization (e.g. scaling `31.1`)  
- Reporting-basis inconsistencies in peer cells  
- Missing PDF evidence for corrected rows  
- Broken source references  
- Unexpected company additions/removals vs 34  
- Unexplained observation-count changes  
- Historical coverage consistency  
- Schema compatibility with Phase 13/14 field expectations  

All checks recorded in `validation_checks.csv`. Remediation is incomplete if any error-class check fails.

---

## 4. Explicit non-goals

- Downloading ADMM or other missing reports  
- Fabricating PSO revenue  
- Overwriting Phase 13 findings / Phase 14 peer results  
- Weakening n≥4 / n=3 multi-method / basis isolation rules  
- Treating missing years as zero  

---

## 5. Completion criteria (Phase 15)

Phase 15 is complete only when all are true:

1. Every corrected row has source evidence (PDF path, page, header quote, reason).  
2. Transformations are reproducible from frozen inputs + Stage B script.  
3. Validation checks pass (error class = 0).  
4. Unresolved-issues register lists ADMM, PSO P&L, LUCK consol revenue (if unrebound), residual unit_unknown.  
5. Before/after tables compare against Phase 13/14 baselines without rewriting them.  
6. Investigation (Stage A) and remediation (Stage B) reports both exist.

---

## 6. Expected directional impact (hypothesis, not claimed results)

| Change | Direction |
|---|---|
| Usable companies (abs-PKR) | 31 → potentially 33 if ILP+LUCK clear unit gate (LUCK may be partial) |
| Peer-eligible count | May rise if ILP (textile) / LUCK (cement) meet Phase 14 basis+n rules after correction — **must re-evaluate, not assume** |
| Historical participants | Likely +ILP and possibly +LUCK unconsolidated series |
| Industry peer depth | Cement/textile *n* may improve; still exclude industries &lt;3 |
| PSO / ADMM | No automatic universe growth |

Exact counts require Stage B execution + validation.
