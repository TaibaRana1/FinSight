# Causes Wave 2 Batch 1 — Phases 3–6 Report

**Date:** 2026-03-08  
**Status:** PASS  
**Companies:** DGKC (unconsolidated), BWCL (separate), PIOC (separate)  
**Artefact root:** `data/cause_identification/wave2/batch1_strong_eligible/`  
**Validation JSON:** `data/cause_identification/wave2/batch1_strong_eligible/validation/batch1_full_validation.json`  
**Companion run log:** `.../validation/batch1_phase3_6_run.json`

---

## 1. What was done

1. Parameterized Phase 3–6 services to accept Wave 2 input paths + `company_tracks` (Tier A defaults unchanged).
2. Ran Phase 3–6 into the isolated Batch 1 tree (no writes to frozen Tier A `phase1`–`phase6`).
3. Validated presence, company IDs, bases, evidence refs, and classification honesty.
4. Confirmed frozen Tier A fingerprints unchanged vs Batch 1 Phase 1–2 baseline.
5. Enabled dossier `lanes.cause_identification=true` for DGKC / BWCL / PIOC only after validation PASS.
6. Presentation service overlays validated Wave 2 Batch 1 artefacts onto the Tier A index.

---

## 2. Phase summaries

| Phase | Key outcomes |
|---|---|
| 1 (prior) | 3 companies ELIGIBLE; 127 comparable change rows |
| 2 (prior) | 6 ANOMALOUS / 15 WATCH / 30 NORMAL / 76 INSUFFICIENT_HISTORY |
| 3 | 21 priority analyses: 2 DIRECT_MATHEMATICAL / 2 PARTIAL / 17 ASSOCIATIVE_ONLY |
| 4 | 48 relationship evaluations; 9 INSUFFICIENT_HISTORY; associations present without causal claims |
| 5 | 21 explanations; validation_pass=true; 94 claims all evidence-referenced |
| 6 | 21 interpretations; validation_pass=true; causation_asserted=false |

Per-company Phase 2 honesty:

| Company | ANOMALOUS | WATCH | NORMAL | INSUFFICIENT_HISTORY |
|---|---:|---:|---:|---:|
| DGKC | 2 | 8 | 14 | 27 |
| BWCL | 2 | 2 | 9 | 23 |
| PIOC | 2 | 5 | 7 | 26 |

---

## 3. Validation results

`batch1_full_validation.json` → **PASS**

- All Phase 1–6 required artefacts present under Wave 2 tree  
- Company IDs restricted to DGKC/BWCL/PIOC  
- Reporting bases match research tracks  
- Observation IDs present on Phase 1 change rows  
- Explanations only for ANOMALOUS/WATCH  
- No forbidden causal language  
- Frozen Tier A fingerprints match baseline  
- Frozen Tier A artefacts do not contain Wave 2 company IDs  

---

## 4. Dossier lane enablement

| Company | `cause_identification` | `mid2_trust` | default basis | Periods |
|---|---|---|---|---|
| DGKC | **true** | true | unconsolidated | FY2024, FY2025 |
| BWCL | **true** | true | separate | FY2024, FY2025 |
| PIOC | **true** | true | separate | FY2024, FY2025 |
| SYS | false (unchanged) | true | consolidated | — |

Focused tests: `scripts/platform_kernel/tests/test_wave2_batch1_causes_lanes.py` → **6/6 OK**

---

## 5. Frozen Tier A

Fingerprints verified unchanged for Phase 1–2 core artefacts (and Phase 3–6 fingerprints untouched by Wave 2 writes). Wave 2 research remains under `wave2/batch1_strong_eligible/` only.

---

## 6. Limitations

- Wave 2 Batch 1 still carries substantial `INSUFFICIENT_HISTORY` on early years (honest, not suppressed).
- CCAI peer lane remains disabled for these three companies.
- Presentation overlay loads Wave 2 only when Batch 1 Phase 1/2/5/6 artefacts are present.
- Phase 7 freeze merge into Tier A tree was intentionally **not** performed.
