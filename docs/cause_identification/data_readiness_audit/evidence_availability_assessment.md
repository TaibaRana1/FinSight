# 7. Evidence Availability Assessment

## Stage B observation evidence

Columns used for grounding:

- `source_pdf_relative_path` / `source_report_filename`  
- `source_pdf_page_number`  
- `evidence_ref_id` (when bound)  
- `observation_id`  
- `report_id`

**Allowlist:** `data/ccai/phase11/pdf_access_allowlist_v1.json` — **122** entries, **122** present on disk (recalculated; supersedes “127 PDFs”).

**Eligible cohort probe (prior audit):** for dense ≥3 eligible tracks’ consecutive year-keys, PDF path+page coverage was **62/62**.

## Completeness bands

| Band | Definition |
|---|---|
| Complete evidence | Value + document + page (+ optional evidence_ref) |
| Partial evidence | Value + document, page or ref missing |
| Missing evidence | Value without document/page — label **unverified** |
| Unverified extracted | Mid upload not verified — out of Stage B v1 |

## Phase 14 historical linkage gap

Documented: only **56/177** Phase 14 observation IDs link cleanly (consolidated-oriented).  
**Do not** invent OIDs. Cause MVP grounds to **Stage B**, not Phase 14 finding linkage.

## Report Trust

Mid verification (`verify_claim`, external audit pipeline) remains the pattern for **uploaded** reports. It does not replace Stage B page citations for PSX research observations.

## Academic implication

Evidence-grounded MVP explanations are feasible for Tier A tracks using Stage B citations without fabricating evidence.
