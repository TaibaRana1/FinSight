# 6. Data Quality Assessment

Companion detail: [data_quality_problems.md](./data_quality_problems.md).  
Sources: Stage B CUR rows; `_phase1_recalc.json`; prior `_audit_data.json` quality counters.

## Per-observation quality checklist

| Check | How determined | Typical result on Stage B |
|---|---|---|
| Value valid | `analysis_value_pkr` present, not missing, not quarantined | **3,347** usable CUR rows (recalc) |
| Unit known | `unit` + PKR normalization path | Known for analysis field; ignore raw multi-scale originals |
| Reporting basis known | `reporting_basis` ∈ {separate, consolidated, unconsolidated} | Required for eligibility |
| Source document exists | `source_pdf_relative_path` ∈ allowlist (122/122 on disk) | Strong on eligible tracks |
| Source page available | `source_pdf_page_number` | Strong on dense tracks; gaps elsewhere → unverified label |
| Evidence reference valid | `evidence_ref_id` / `observation_id` | Prefer observation_id always; ref_id when bound |
| Extraction / verification reliable | quarantine / availability / remediation flags | Exclude quarantine from math |

## Cohort evidence completeness

| Cohort | Evidence posture |
|---|---|
| Cross fully eligible tracks | Complete enough for MVP citations (prior 62/62 year-key PDF probe) |
| Partial / minimal companies | Partial — metric-level |
| Phase 14 finding attach | Often missing OIDs (56/177) — documented historical gap |
| Unverified extracted Mid uploads | Not in Stage B; out of v1 |

## Do not fabricate

Missing pages, payables, or verification stamps must surface as **missing information** in explanations.
