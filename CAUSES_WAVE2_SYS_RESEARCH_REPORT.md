# Causes Wave 2 — SYS Research Report

**Date:** 2026-03-08  
**Status:** Research completed with honest insufficient Stage B history  
**Dossier Causes lane:** **NOT enabled** (`cause_identification=false`)  
**Artefact root:** `data/cause_identification/wave2/batch3_sys/`  
**Validation:** `.../validation/sys_research_validation.json`  
**Research status:** `.../research/research_status.json`

---

## 1. Scope and honesty rules

SYS was researched beyond Stage B’s two-year window using Mid-2 company gold, Mid-2 metrics, SBP FSA independent series, and available AR report texts. Findings are separated into:

1. **Insufficient historical data** — Stage B Phase 2 cannot form robust baselines  
2. **Completed research with no Stage B priority findings** — all Stage B rows are `INSUFFICIENT_HISTORY` (not a fake clean result)  
3. **Observed Mid-2 / SBP changes with evidence** — documented, but **not** promoted to dossier Causes anomalies  
4. **Documentary snippets** — contextual only; **not** asserted as causes  

No fabricated explanations. No writes into frozen Tier A.

---

## 2. Sources used / attempted

| Source | Years / coverage | Role |
|---|---|---|
| Stage B `corrected_observations.csv` | SYS consolidated + unconsolidated **FY2023–FY2024** | Causes Phase 1–2 input |
| Mid-2 `companies/SYS/FY2023` | FY2023 current + FY2022 comparative in cleaned periods | Evidence-bearing YoY changes |
| Mid-2 `companies/SYS/FY2024` | FY2024 current + FY2023 comparative | Primary Mid-2 observed changes |
| Mid-2 `metrics/SYS_metrics.json` | FY2024 / FY2025 headline ratios | Coverage beyond Stage B |
| Mid-2 reports `SYS_FY2023/24_report.txt`, `SYS_FY2025_report.txt` | Narrative context | Documentary snippet search |
| SBP FSA `FY19_FY24` + `FY20_FY25` SYS.json | Unconsolidated FY19–FY25 (edition-dependent) | External multi-year series |
| Local SYS annual PDFs in this checkout | **Not found** | Gap — Mid-2 refs point to expansion PDF paths that may be external |

Full inventory: `wave2/batch3_sys/research/source_inventory.json`

---

## 3. Stage B Causes Phase 1–2 (isolated)

Track researched: **SYS unconsolidated** (audit best_basis).

| Signal | Value |
|---|---|
| Eligibility | PARTIALLY_ELIGIBLE (0 fully ELIGIBLE metrics) |
| Comparable change rows | 8 (FY2024 vs FY2023 only) |
| Phase 2 classifications | **8 / 8 INSUFFICIENT_HISTORY** |
| ANOMALOUS / WATCH | **0** |
| Status label | `completed_with_honest_insufficient_history` |

Interpretation: Stage B research ran to completion. The outcome is **insufficient history**, not “completed with no findings because nothing changed.”

Artefacts: `batch3_sys/phase1/`, `batch3_sys/phase2/`

---

## 4. Mid-2 observed financial changes (evidence-bearing, non-Stage-B)

From Mid-2 cleaned periods (consolidated; FY2023→FY2024), large observed changes (≥15%):

| Metric | YoY | Approx % change | Evidence |
|---|---|---:|---|
| Revenue | 2023→2024 | +26.3% | Mid-2 evidence/observation IDs + PDF page refs |
| GrossProfit | 2023→2024 | +15.8% | same |
| CurrentAssets | 2023→2024 | +23.4% | same |
| TotalEquity | 2023→2024 | +19.8% | same |

Also noted in Mid-2 FY2024 cleaned cross-check: GrossProfit restatement/reclassification between AR2023 original and AR2024 comparative (`restated_or_reclassified_in_AR2024`).

These are **meaningful financial changes with provenance**, but they are **not** Stage B Phase-2 anomaly classifications and are **not** dossier Causes findings.

Artefact: `research/mid2_observed_changes.json`

---

## 5. SBP FSA external series (FY20–FY25)

25 external series change rows extracted for mapped balance-sheet / proxy items (scale applied; basis=unconsolidated per SBP file). Largest absolute percentage moves include long-term borrowings, total assets, trade receivables, and cash across 2020–2024.

Honesty note: SBP rows improve temporal coverage beyond Stage B but are **not** linked to Stage B observation IDs and were **not** ingested into Causes Phases 3–6.

Artefact: `research/sbp_fsa_series_changes.json`

---

## 6. Documentary explanations

Large Mid-2 changes were checked against available report texts:

| Metric | Documentary status |
|---|---|
| Revenue | SNIPPETS_FOUND (contextual) |
| GrossProfit | SNIPPETS_FOUND (contextual) |
| TotalEquity | SNIPPETS_FOUND (contextual) |
| CurrentAssets | INSUFFICIENT_DOCUMENTARY_EVIDENCE |

Snippets are **not** causal claims.

Artefact: `research/documentary_snippets.json`

---

## 7. Remaining gaps (block dossier Causes)

1. Stage B still only has SYS FY2023–FY2024 → thin for modified-z baselines.  
2. Need Stage B ingest of additional years (from Mid-2 gold / AR expansion / SBP-aligned observations) before Tier-A-like Phases 3–6.  
3. Mid-2 FY2025 metrics exist as headline ratios, but Causes-compatible Stage B observation rows for FY2025 are not in the corrected observations pack used here.  
4. Local annual PDFs were not available in this checkout at research time.  
5. Until Phases 3–6 exist on a validated multi-year Stage B track, SYS Causes remains `not_integrated`.

---

## 8. Decision

| Decision | Value |
|---|---|
| SYS Causes dossier lane | **false** (honest) |
| Module presentation | Trust Mid-2 continues; Causes stays outside coverage |
| Next research step | Stage B multi-year ingest for SYS, then re-enter Wave 2 thin-history → full Phases 1–6 under `batch3_sys` |

Frozen Tier A fingerprints verified untouched during SYS research.
