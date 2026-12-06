# Evidence & Observation Access Report

**Status:** COMPLETE

---

## 1. Relationship path (Phase 1 verified)

```
source_finding_id
  → explanation_id (Phase 13)
  → finding_evidence rows
  → source_observation_id
  → corrected_observations.observation_id
  → source_pdf_relative_path + page
```

Phase 17 uses `experimental_finding_evidence.csv`, with Phase 18 `observation_mapping.csv` as lineage overlay links.

---

## 2. Evidence service

**Module:** `scripts/ccai/evidence_service.py`

Exposes:

- Deterministic `evidence_id` (hash-stable; research CSVs lack native evidence IDs)
- `finding_id`, observation ID, metric, value text, unit, PDF path/page
- `missing_fields` when relationships incomplete
- `allowlisted` flag vs derived PDF allowlist

**Does not invent missing evidence.** Missing findings return empty lists; `missing_evidence_findings()` reports gaps explicitly.

Evidence row counts after load (Phase 13 + 17 + 18 lineage links): **1067** (see generation manifest).

---

## 3. Observations service

**Module:** `scripts/ccai/observations_service.py`  
**Source:** `phase15_dataset_remediation/stage_b/corrected_observations.csv`  
**Count:** **8154**

- Blank `analysis_value_pkr` / numeric fields → `None` (never coerced to `0`)
- Quarantine flags preserved
- Company / year / basis filters supported

---

## 4. PDF path restriction

- Derived allowlist: `data/ccai/derived/pdf_allowlist_v1.json` (**122** paths)
- Roots limited to `data/raw/psx/` and `data/raw/company_expansion/`
- PSO catalogue-only paths excluded from analytic allowlist
- `validate_allowlisted_path()` rejects absolute paths, `..` traversal, and non-allowlisted refs
- No PDF streaming implemented in Phase 2

---

## 5. Example join

Finding `ANOM_00003_KOHC_2022_separate_asset_turnover` → evidence rows with observation IDs such as `KOHC_FY2022_SEPARATE_PL_revenue_CUR_2022` → PDF `data/raw/psx/cement/KOHC/annual/FY2022.pdf` + page.
