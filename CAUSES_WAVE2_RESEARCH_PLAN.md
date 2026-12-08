# Causes Wave 2 — Research Expansion Plan

**Date:** 2026-03-08  
**Companion audit:** `CAUSES_WAVE2_READINESS_AUDIT.json`  
**Principle:** Expand genuine Causes research. Never mark unresearched companies completed. Never overwrite Tier A frozen Phases 1–6.

---

## 1. Current coverage (frozen)

Causes Phases 1–6 are integrated for **8 Tier A** companies only:

`FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL`

| Artefact signal | Value |
|---|---|
| Phase 1 companies evaluated | 8 |
| Phase 1 comparable change records | 442 |
| Phase 2 anomaly rows | 442 (25 ANOMALOUS / 47 WATCH / 145 NORMAL / 225 INSUFFICIENT_HISTORY) |
| Input | Stage B `corrected_observations.csv` (8154 rows) |
| Cohort gate | `DEFAULT_COMPANY_TRACKS` in `metric_dictionary.py` |

Dossier Trust-only / Mid-2 companies outside this set correctly show Causes = `not_integrated`.

---

## 2. Audit summary — who lacks Causes

Across Mid-2 eligible + priority Trust-only names:

| Batch hint | Companies | Meaning |
|---|---|---|
| **already_integrated** | FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL | Frozen Causes present |
| **wave2_research_ready (strong)** | **DGKC, BWCL, PIOC** | Stage B track ≥3y + **ELIGIBLE** metrics (true research start) |
| **wave2_partial_ready** | KAPCO, SEARL, ATRL, FATIMA, POWER | ≥3y but only PARTIAL metrics (0 fully ELIGIBLE) |
| **wave2_thin_history** | SYS, HCAR, PRL, ANL, FML | 2y (or thin) — YoY possible; robust anomaly baselines weak → expect many `INSUFFICIENT_HISTORY` |
| **wave2_needs_metric_repair** | HUBC, INDU, ACPL, GATM | ≤1 usable year and/or no comparable YoY set |
| **needs_stage_b_or_mid2_ingest** | **ILP, LUCK** | Mid-2 gold exists; **no Stage B Causes rows** |

Priority list vs readiness:

| Priority company | Stage B basis / years | Status | Blocker |
|---|---|---|---|
| SYS | unconsolidated 2023–2024 | PARTIAL, thin | Need ≥3y for Tier-A-like detection; Mid-2 has more years than Stage B |
| HCAR | separate 2023–2024 | PARTIAL, thin | Same |
| HUBC | consolidated 2024 | insufficient | Only 1 Stage B year |
| ILP | — | **no Stage B** | Must ingest Mid-2 → Stage B (or Causes-compatible observations) |
| INDU | separate 2024 | insufficient | Only 1 Stage B year |
| KAPCO | separate 2021–2024 | PARTIAL | Runnable as partial cohort |
| LUCK | — | **no Stage B** | Must ingest Mid-2 first |
| PRL | separate 2023–2024 | PARTIAL, thin | Thin history |
| SEARL | unconsolidated 2023–2025 | PARTIAL | Already in OPTIONAL_COMPANIES; runnable |

Strongest net-new ELIGIBLE Mid-2 names (not in priority list but ready now): **DGKC (12 metrics), BWCL (2), PIOC (4)**.

---

## 3. Methodology constraints (must reuse)

Same stack as Tier A — do **not** invent a parallel detection design:

1. **Phase 1** — eligibility + YoY financial changes (`engine.run_phase1_pipeline` / Stage B loader)  
2. **Phase 2** — modified-z anomaly classification on change series  
3. **Phase 3** — contribution / accounting identities  
4. **Phase 4** — cross-statement relationships  
5. **Phase 5** — explanation assembly / claims / conflicts  
6. **Phase 6** — impact / severity interpretation  
7. **Phase 7** — presentation freeze (after validation)

Evidence standards unchanged: Stage B observation IDs, PDF page refs, basis isolation, no fabricated causes. Insufficient evidence → explicit `INSUFFICIENT_HISTORY` / exclusions — never silent zeros.

---

## 4. Isolation rule (frozen Tier A untouched)

All Wave 2 writes go under a **new tree**, never into existing phase folders until validated merge:

```
data/cause_identification/wave2/
  batch1_strong_eligible/
    phase1/ … phase6/
    freeze_manifests/
    validation/
  batch2_partial/
  batch3_thin_history/
  batch4_stage_b_ingest/
  batch5_repair_and_remaining/
```

Adapters / dossier registry gain Wave 2 companies **only after** per-company validation of that batch’s artefacts.

---

## 5. Proposed research batches

### Batch 1 — Strong eligible (execute first)

**Companies:** DGKC, BWCL, PIOC  
**Tracks:** DGKC `unconsolidated`; BWCL `separate`; PIOC `separate`  
**Why:** Real ELIGIBLE metric sets + ≥3 years on Stage B.  
**Expected:** Full Phase 1–6 run into `wave2/batch1_strong_eligible/`; anomaly + explanation artefacts; then dossier lane enablement after validation.

### Batch 2 — Partial-ready priority + peers

**Companies:** KAPCO, SEARL, ATRL, FATIMA, POWER  
**Why:** ≥3 years; PARTIAL metrics only — research must disclose partial coverage.  
**Includes priority:** KAPCO, SEARL.

### Batch 3 — Thin-history priority (honest insufficient)

**Companies:** SYS, HCAR, PRL (+ ANL, FML if desired)  
**Why:** Priority coverage, but expect high `INSUFFICIENT_HISTORY`. Still produce Phase 1–2 artefacts that **prove** honesty rather than inventing anomalies.  
**Parallel work:** Extend Stage B years from Mid-2 gold / annual PDFs where Stage B lags Mid-2 (SYS especially).

### Batch 4 — Stage B ingest blockers

**Companies:** ILP, LUCK (then revisit HUBC, INDU)  
**Work:** Map Mid-2 cleaned/metrics gold → Causes-compatible Stage B observation rows (or dedicated wave2 observation pack), validate units/basis/pages, **then** re-enter Batch 2/3 gates.  
**Do not** dossier-integrate Causes until ingest + Phases 1–6 succeed.

### Batch 5 — Remaining Mid-2 + repairs

**Companies:** ACPL, GATM, ANL, FML, plus any still blocked after Batch 4  
**Work:** Metric repair, additional fiscal years, basis conflicts (`INCOMPATIBLE_BASIS`), then research rerun.

---

## 6. Validation gate (per company, before dossier)

A company may receive `lanes.cause_identification=true` only if:

1. Wave 2 Phase 1–6 artefacts exist under the batch tree  
2. Finding envelopes adapt without fabrication  
3. Evidence refs resolve to Stage B / PDF provenance  
4. Module status would be `completed_with_findings` **or** explicit completed/insufficient classifications — never pretends Tier A completeness when only PARTIAL  
5. Existing Tier A freeze hashes unchanged  
6. SYS Trust Mid-2 gold and KOHC attenuated CCAI unchanged  

If evidence insufficient → keep Causes `not_integrated` **or** integrate with explicit insufficient artefacts — never `completed_no_findings` as a fake clean result.

---

## 7. Execution order (next steps)

1. ~~Audit readiness~~ → `CAUSES_WAVE2_READINESS_AUDIT.json`  
2. ~~Publish this plan~~  
3. **Implement Wave 2 batch runner** (custom tracks → isolated output dir; Phase 1–6; no overwrite of frozen Tier A)  
4. **Execute Batch 1** (DGKC, BWCL, PIOC)  
5. Validate Batch 1 → optional dossier integration for those three  
6. Continue Batches 2→5  

---

## 8. Important expectation for priority names

Expanding Causes to **SYS / HCAR / HUBC / ILP / INDU / LUCK / PRL** is **not** a presentation toggle. Most are blocked by Stage B history or missing Stage B rows. Wave 2 will:

- Research **DGKC / BWCL / PIOC** immediately (strongest genuine expansion)  
- Research **KAPCO / SEARL** in Batch 2  
- Treat **SYS / HCAR / PRL** as thin-history research with honest insufficient outcomes until more years are ingested  
- **Ingest Stage B for ILP / LUCK** before Causes claims are possible  

Goal: substantially increase **genuine** Causes coverage across PSX Mid-2 companies without diluting evidence standards.
